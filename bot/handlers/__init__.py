"""
VideoBot Pro - Handlers Package
Централизованная регистрация всех обработчиков бота
"""

import structlog
from aiogram import Dispatcher

from .start import router as start_router
from .batch_download import router as batch_download_router
from .subscription_check import router as subscription_check_router, init_subscription_checker

logger = structlog.get_logger(__name__)


def setup_handlers(dp: Dispatcher) -> None:
    """
    Регистрация всех обработчиков в диспетчере
    
    Args:
        dp: Диспетчер aiogram
    """
    
    # Порядок регистрации важен - более специфичные обработчики должны быть выше
    routers = [
        # Основные команды (высокий приоритет)
        start_router,
        
        # Системные обработчики
        subscription_check_router,
        
        # Основная функциональность (средний приоритет)
        batch_download_router,
        
        # TODO: Добавить остальные роутеры по мере создания
        # premium_router,
        # settings_router,
        # admin_commands_router,
        # trial_system_router,
        # callback_handlers_router,
        # error_handlers_router,
    ]
    
    # Регистрируем все роутеры
    for router in routers:
        dp.include_router(router)
        logger.info(f"Registered router: {router.name}")
    
    logger.info(f"Total routers registered: {len(routers)}")


def setup_handler_dependencies(bot) -> None:
    """
    Инициализация зависимостей для обработчиков
    
    Args:
        bot: Экземпляр бота
    """
    
    # Инициализируем проверяльщик подписок
    init_subscription_checker(bot)
    
    logger.info("Handler dependencies initialized")


# Список всех доступных роутеров для экспорта
__all__ = [
    "setup_handlers",
    "setup_handler_dependencies",
    "start_router",
    "batch_download_router", 
    "subscription_check_router",
]