"""
VideoBot Pro - Main Bot Application
Основное приложение Telegram бота
"""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from shared.config.settings import settings
from shared.config.database import init_database, close_database
from shared.services.redis import init_redis, close_redis
from bot.handlers import setup_handlers
from bot.middlewares import setup_middlewares
from bot.utils.startup import perform_startup_checks, sync_required_channels

# Настройка логирования
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="ISO"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        min_level=logging.getLevelName(settings.LOG_LEVEL)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


class VideoBotApp:
    """Главное приложение VideoBot"""
    
    def __init__(self):
        self.bot: Bot = None
        self.dp: Dispatcher = None
        self.storage: RedisStorage = None
        self.webapp: web.Application = None
    
    async def create_bot(self) -> Bot:
        """Создать экземпляр бота"""
        bot = Bot(
            token=settings.BOT_TOKEN,
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
                protect_content=settings.is_production(),
                link_preview_is_disabled=True,
            )
        )
        
        # Проверяем токен
        try:
            bot_info = await bot.get_me()
            logger.info(f"Bot initialized: @{bot_info.username} ({bot_info.full_name})")
        except Exception as e:
            logger.error(f"Invalid bot token: {e}")
            raise
        
        return bot
    
    async def create_dispatcher(self) -> Dispatcher:
        """Создать диспетчер"""
        # Настройка Redis storage для FSM
        redis_storage = RedisStorage.from_url(
            settings.REDIS_URL,
            key_builder_prefix=f"{settings.REDIS_PREFIX}fsm:"
        )
        
        dp = Dispatcher(storage=redis_storage)
        self.storage = redis_storage
        
        # Регистрация middleware и handlers
        setup_middlewares(dp)
        setup_handlers(dp)
        
        logger.info("Dispatcher configured successfully")
        return dp
    
    async def startup(self):
        """Инициализация при запуске"""
        logger.info("Starting VideoBot Pro v{}", settings.APP_VERSION)
        
        # Инициализация зависимостей
        await init_database()
        await init_redis()
        
        # Создание бота и диспетчера
        self.bot = await self.create_bot()
        self.dp = await self.create_dispatcher()
        
        # Проверки при запуске
        await perform_startup_checks(self.bot)
        
        # Синхронизация обязательных каналов из ENV
        await sync_required_channels()
        
        # Настройка webhook если нужно
        if settings.WEBHOOK_URL:
            await self.setup_webhook()
        else:
            logger.info("Running in polling mode")
        
        logger.info("VideoBot started successfully")
    
    async def setup_webhook(self):
        """Настройка webhook"""
        try:
            webhook_url = f"{settings.WEBHOOK_URL.rstrip('/')}{settings.WEBHOOK_PATH}"
            
            await self.bot.set_webhook(
                url=webhook_url,
                drop_pending_updates=True,
                allowed_updates=self.dp.resolve_used_update_types(),
                secret_token=settings.WEBHOOK_SECRET
            )
            
            # Создание веб-приложения
            self.webapp = web.Application()
            
            # Настройка webhook handler
            webhook_requests_handler = SimpleRequestHandler(
                dispatcher=self.dp,
                bot=self.bot,
                secret_token=settings.WEBHOOK_SECRET
            )
            
            webhook_requests_handler.register(
                self.webapp, 
                path=settings.WEBHOOK_PATH
            )
            
            # Health check endpoint
            self.webapp.router.add_get('/health', self.health_check)
            self.webapp.router.add_get('/metrics', self.metrics_endpoint)
            
            setup_application(self.webapp, self.dp, bot=self.bot)
            
            logger.info(f"Webhook configured: {webhook_url}")
            
        except Exception as e:
            logger.error(f"Failed to setup webhook: {e}")
            raise
    
    async def health_check(self, request: web.Request) -> web.Response:
        """Health check endpoint"""
        from shared.config.database import DatabaseHealthCheck
        from shared.services.redis import redis_health_check
        
        try:
            # Проверяем все компоненты
            db_health = await DatabaseHealthCheck.check_connection()
            redis_health = await redis_health_check()
            
            bot_info = await self.bot.get_me()
            
            health_status = {
                "status": "healthy" if all([
                    db_health["status"] == "healthy",
                    redis_health["status"] == "healthy"
                ]) else "unhealthy",
                "version": settings.APP_VERSION,
                "bot": {
                    "username": bot_info.username,
                    "id": bot_info.id
                },
                "components": {
                    "database": db_health,
                    "redis": redis_health
                },
                "uptime_seconds": 0,  # TODO: Добавить uptime
            }
            
            status_code = 200 if health_status["status"] == "healthy" else 503
            
            return web.json_response(health_status, status=status_code)
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return web.json_response(
                {"status": "unhealthy", "error": str(e)},
                status=503
            )
    
    async def metrics_endpoint(self, request: web.Request) -> web.Response:
        """Prometheus metrics endpoint"""
        try:
            from monitoring.metrics import generate_metrics
            metrics_data = await generate_metrics()
            
            return web.Response(
                text=metrics_data,
                content_type="text/plain; version=0.0.4; charset=utf-8"
            )
        except Exception as e:
            logger.error(f"Metrics generation failed: {e}")
            return web.Response(
                text=f"# Error generating metrics: {e}",
                content_type="text/plain"
            )
    
    async def shutdown(self):
        """Завершение работы"""
        logger.info("Shutting down VideoBot...")
        
        # Закрываем webhook
        if settings.WEBHOOK_URL:
            try:
                await self.bot.delete_webhook(drop_pending_updates=True)
                logger.info("Webhook deleted")
            except Exception as e:
                logger.error(f"Failed to delete webhook: {e}")
        
        # Закрываем соединения
        if self.storage:
            await self.storage.close()
        
        if self.bot:
            await self.bot.session.close()
        
        # Закрываем базу данных и Redis
        await close_database()
        await close_redis()
        
        logger.info("VideoBot shutdown completed")
    
    async def run_polling(self):
        """Запуск в режиме polling"""
        try:
            await self.startup()
            logger.info("Starting polling...")
            
            await self.dp.start_polling(
                self.bot,
                allowed_updates=self.dp.resolve_used_update_types(),
                drop_pending_updates=True
            )
            
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        except Exception as e:
            logger.error(f"Polling error: {e}")
            raise
        finally:
            await self.shutdown()
    
    async def run_webhook(self, host: str = "0.0.0.0", port: int = 8000):
        """Запуск в режиме webhook"""
        try:
            await self.startup()
            
            # Запуск веб-сервера
            runner = web.AppRunner(self.webapp)
            await runner.setup()
            
            site = web.TCPSite(runner, host, port)
            await site.start()
            
            logger.info(f"Webhook server started on {host}:{port}")
            
            # Ожидание завершения
            await asyncio.Event().wait()
            
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        except Exception as e:
            logger.error(f"Webhook server error: {e}")
            raise
        finally:
            await self.shutdown()


@asynccontextmanager
async def lifespan_context():
    """Context manager для управления жизненным циклом приложения"""
    app = VideoBotApp()
    try:
        await app.startup()
        yield app
    finally:
        await app.shutdown()


async def main():
    """Основная функция запуска"""
    # Проверка конфигурации
    if not settings.BOT_TOKEN:
        logger.error("BOT_TOKEN is not set")
        sys.exit(1)
    
    # Создание приложения
    app = VideoBotApp()
    
    try:
        if settings.WEBHOOK_URL:
            # Webhook режим
            await app.run_webhook(
                host=settings.API_HOST,
                port=settings.API_PORT
            )
        else:
            # Polling режим
            await app.run_polling()
    
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application crashed: {e}")
        sys.exit(1)


def run_bot():
    """Функция для запуска из скриптов"""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run_bot()