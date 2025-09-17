"""
VideoBot Pro - Database Configuration
Настройка подключения к PostgreSQL и управление сессиями
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional
from sqlalchemy import create_engine, event, pool
from sqlalchemy.ext.asyncio import (
    AsyncSession, 
    AsyncEngine,
    create_async_engine,
    async_sessionmaker
)
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import DisconnectionError, OperationalError
import structlog

from .settings import settings

logger = structlog.get_logger(__name__)

class DatabaseConfig:
    """Конфигурация базы данных"""
    
    def __init__(self):
        self.async_engine: Optional[AsyncEngine] = None
        self.sync_engine = None
        self.async_session_factory: Optional[async_sessionmaker] = None
        self.sync_session_factory = None
        self._initialized = False
    
    async def initialize(self):
        """Инициализация подключений к базе данных"""
        if self._initialized:
            return
        
        logger.info("Initializing database connections...")
        
        # Настройки подключения
        connect_args = {
            "server_side_cursors": True,
            "prepared_statement_cache_size": 100,
            "statement_cache_size": 100,
        }
        
        # Асинхронный движок
        self.async_engine = create_async_engine(
            settings.get_database_url(async_driver=True),
            echo=settings.DATABASE_ECHO,
            pool_size=settings.DATABASE_POOL_SIZE,
            max_overflow=settings.DATABASE_MAX_OVERFLOW,
            pool_pre_ping=True,
            pool_recycle=3600,  # Пересоздавать соединения каждый час
            poolclass=QueuePool,
            connect_args=connect_args,
            # Настройки для production
            pool_timeout=30,
            execution_options={
                "isolation_level": "READ_COMMITTED",
                "autocommit": False,
            }
        )
        
        # Синхронный движок для миграций и утилит
        self.sync_engine = create_engine(
            settings.get_database_url(async_driver=False),
            echo=settings.DATABASE_ECHO,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            pool_recycle=3600,
            poolclass=QueuePool,
        )
        
        # Фабрики сессий
        self.async_session_factory = async_sessionmaker(
            self.async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=True,
            autocommit=False
        )
        
        self.sync_session_factory = sessionmaker(
            self.sync_engine,
            class_=Session,
            expire_on_commit=False,
            autoflush=True,
            autocommit=False
        )
        
        # Настройка событий
        self._setup_events()
        
        # Проверка подключения
        await self._test_connection()
        
        self._initialized = True
        logger.info("Database connections initialized successfully")
    
    def _setup_events(self):
        """Настройка событий SQLAlchemy"""
        
        @event.listens_for(self.async_engine.sync_engine, "connect")
        def on_connect(dbapi_connection, connection_record):
            """Событие при подключении"""
            logger.debug("Database connection established")
            
            # Настройки PostgreSQL
            with dbapi_connection.cursor() as cursor:
                # Устанавливаем таймзону
                cursor.execute("SET timezone TO 'UTC'")
                # Настройки для оптимизации
                cursor.execute("SET statement_timeout = '300s'")
                cursor.execute("SET lock_timeout = '30s'")
                cursor.execute("SET idle_in_transaction_session_timeout = '60s'")
        
        @event.listens_for(self.async_engine.sync_engine, "checkout")
        def on_checkout(dbapi_connection, connection_record, connection_proxy):
            """Событие при получении соединения из пула"""
            connection_record.info['checkout_time'] = asyncio.get_event_loop().time()
        
        @event.listens_for(self.async_engine.sync_engine, "checkin")
        def on_checkin(dbapi_connection, connection_record):
            """Событие при возврате соединения в пул"""
            if 'checkout_time' in connection_record.info:
                checkout_time = connection_record.info.pop('checkout_time')
                duration = asyncio.get_event_loop().time() - checkout_time
                if duration > 10:  # Логируем долгие операции
                    logger.warning(f"Long database operation: {duration:.2f}s")
        
        @event.listens_for(self.async_engine.sync_engine, "invalidate")
        def on_invalidate(dbapi_connection, connection_record, exception):
            """Событие при потере соединения"""
            logger.warning(f"Database connection invalidated: {exception}")
    
    async def _test_connection(self):
        """Тестирование подключения к базе данных"""
        try:
            async with self.get_async_session() as session:
                result = await session.execute("SELECT 1")
                assert result.scalar() == 1
                logger.info("Database connection test successful")
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            raise
    
    @asynccontextmanager
    async def get_async_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Получить асинхронную сессию с автоматическим управлением транзакциями"""
        if not self._initialized:
            await self.initialize()
        
        session = self.async_session_factory()
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            await session.close()
    
    @asynccontextmanager
    async def get_sync_session(self) -> Session:
        """Получить синхронную сессию"""
        if not self._initialized:
            await self.initialize()
        
        session = self.sync_session_factory()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Sync database session error: {e}")
            raise
        finally:
            session.close()
    
    async def create_all_tables(self):
        """Создать все таблицы (для разработки)"""
        if not self._initialized:
            await self.initialize()
        
        from shared.models import Base
        
        logger.info("Creating all database tables...")
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("All tables created successfully")
    
    async def drop_all_tables(self):
        """Удалить все таблицы (для тестов)"""
        if not self._initialized:
            await self.initialize()
        
        from shared.models import Base
        
        logger.warning("Dropping all database tables...")
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        logger.warning("All tables dropped")
    
    async def close(self):
        """Закрыть все подключения"""
        if self.async_engine:
            await self.async_engine.dispose()
            logger.info("Async database engine disposed")
        
        if self.sync_engine:
            self.sync_engine.dispose()
            logger.info("Sync database engine disposed")
        
        self._initialized = False

# Глобальный экземпляр конфигурации
db_config = DatabaseConfig()

# Основные функции для использования в приложении

async def init_database():
    """Инициализация базы данных"""
    await db_config.initialize()

async def close_database():
    """Закрытие подключений к базе данных"""
    await db_config.close()

@asynccontextmanager
async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """Получить асинхронную сессию базы данных"""
    async with db_config.get_async_session() as session:
        yield session

@asynccontextmanager
async def get_sync_session() -> Session:
    """Получить синхронную сессию базы данных"""
    async with db_config.get_sync_session() as session:
        yield session

async def get_async_session_dependency() -> AsyncGenerator[AsyncSession, None]:
    """Зависимость FastAPI для получения сессии"""
    async with get_async_session() as session:
        yield session

# Утилиты для работы с базой данных

class DatabaseHealthCheck:
    """Проверка состояния базы данных"""
    
    @staticmethod
    async def check_connection() -> dict:
        """Проверить подключение к базе данных"""
        try:
            start_time = asyncio.get_event_loop().time()
            
            async with get_async_session() as session:
                result = await session.execute("SELECT 1")
                assert result.scalar() == 1
                
                # Проверяем количество активных соединений
                pool_status = await session.execute(
                    "SELECT count(*) FROM pg_stat_activity WHERE state = 'active'"
                )
                active_connections = pool_status.scalar()
            
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            return {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "active_connections": active_connections,
                "pool_size": settings.DATABASE_POOL_SIZE,
                "timestamp": asyncio.get_event_loop().time()
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": asyncio.get_event_loop().time()
            }
    
    @staticmethod
    async def get_database_stats() -> dict:
        """Получить статистику базы данных"""
        try:
            async with get_async_session() as session:
                # Размер базы данных
                db_size = await session.execute(
                    "SELECT pg_size_pretty(pg_database_size(current_database()))"
                )
                
                # Количество таблиц
                tables_count = await session.execute(
                    "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
                )
                
                # Активные соединения
                connections = await session.execute(
                    """SELECT count(*) as total, 
                       count(*) FILTER (WHERE state = 'active') as active,
                       count(*) FILTER (WHERE state = 'idle') as idle
                       FROM pg_stat_activity"""
                )
                conn_stats = connections.fetchone()
                
                return {
                    "database_size": db_size.scalar(),
                    "tables_count": tables_count.scalar(),
                    "connections": {
                        "total": conn_stats.total,
                        "active": conn_stats.active,
                        "idle": conn_stats.idle
                    }
                }
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {"error": str(e)}

class DatabaseMaintenance:
    """Утилиты для обслуживания базы данных"""
    
    @staticmethod
    async def vacuum_tables():
        """Выполнить VACUUM для всех таблиц"""
        from shared.models import TABLES
        
        try:
            async with get_async_session() as session:
                for table in TABLES:
                    await session.execute(f"VACUUM ANALYZE {table}")
                    logger.info(f"Vacuumed table: {table}")
            
            logger.info("Database vacuum completed")
        except Exception as e:
            logger.error(f"Database vacuum failed: {e}")
            raise
    
    @staticmethod
    async def cleanup_old_analytics(days: int = 90):
        """Очистить старые события аналитики"""
        try:
            from shared.models import AnalyticsEvent
            from datetime import datetime, timedelta
            
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            async with get_async_session() as session:
                result = await session.execute(
                    f"""DELETE FROM analytics_events 
                        WHERE created_at < '{cutoff_date.isoformat()}'
                        AND is_processed = true"""
                )
                
                deleted_count = result.rowcount
                logger.info(f"Deleted {deleted_count} old analytics events")
                
                return deleted_count
        except Exception as e:
            logger.error(f"Analytics cleanup failed: {e}")
            raise
    
    @staticmethod
    async def update_table_statistics():
        """Обновить статистику таблиц для оптимизатора"""
        try:
            async with get_async_session() as session:
                await session.execute("ANALYZE")
            
            logger.info("Table statistics updated")
        except Exception as e:
            logger.error(f"Statistics update failed: {e}")
            raise

# Retry механизм для операций с базой данных

async def with_retry(operation, max_retries: int = 3, delay: float = 1.0):
    """Выполнить операцию с повторами при ошибках подключения"""
    last_exception = None
    
    for attempt in range(max_retries):
        try:
            return await operation()
        except (DisconnectionError, OperationalError) as e:
            last_exception = e
            if attempt < max_retries - 1:
                logger.warning(f"Database operation failed, retrying in {delay}s (attempt {attempt + 1}/{max_retries})")
                await asyncio.sleep(delay)
                delay *= 2  # Exponential backoff
            else:
                logger.error(f"Database operation failed after {max_retries} attempts")
        except Exception as e:
            # Не повторяем для других типов ошибок
            logger.error(f"Non-retryable database error: {e}")
            raise
    
    raise last_exception

# Middleware для автоматического управления сессиями

class DatabaseMiddleware:
    """Middleware для автоматического управления сессиями базы данных"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Инициализируем базу данных если нужно
            if not db_config._initialized:
                await db_config.initialize()
        
        await self.app(scope, receive, send)