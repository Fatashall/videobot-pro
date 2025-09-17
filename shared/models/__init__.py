"""
VideoBot Pro - Models Package
Централизованный импорт всех моделей базы данных
"""

# Базовые классы и константы
from .base import (
    Base,
    BaseModel,
    BaseModelWithSoftDelete,
    BaseModelWithUUID,
    BaseActiveModel,
    BaseFullModel,
    TimestampMixin,
    IDMixin,
    UUIDMixin,
    SoftDeleteMixin,
    ActiveMixin,
    MetadataMixin,
    DescriptionMixin,
    # Константы
    DownloadStatus,
    UserType,
    Platform,
    FileStatus,
    # Утилиты
    get_model_fields,
    model_to_dict_safe,
    bulk_create_or_update,
)

# Основные модели
from .user import User
from .download_batch import DownloadBatch
from .download_task import DownloadTask
from .required_channel import RequiredChannel
from .admin_user import AdminUser, AdminRole, AdminPermission
from .broadcast_message import (
    BroadcastMessage,
    BroadcastStatus,
    BroadcastTargetType,
)
from .payment import (
    Payment,
    PaymentStatus,
    PaymentMethod,
    SubscriptionPlan,
    Currency,
)
from .analytics import (
    AnalyticsEvent,
    DailyStats,
    EventType,
    # Утилиты аналитики
    track_user_event,
    track_download_event,
    track_payment_event,
)

# Все модели для алхимии и миграций
__all__ = [
    # Базовые классы
    "Base",
    "BaseModel",
    "BaseModelWithSoftDelete",
    "BaseModelWithUUID",
    "BaseActiveModel",
    "BaseFullModel",
    
    # Миксины
    "TimestampMixin",
    "IDMixin",
    "UUIDMixin",
    "SoftDeleteMixin",
    "ActiveMixin",
    "MetadataMixin",
    "DescriptionMixin",
    
    # Основные модели
    "User",
    "DownloadBatch",
    "DownloadTask", 
    "RequiredChannel",
    "AdminUser",
    "BroadcastMessage",
    "Payment",
    "AnalyticsEvent",
    "DailyStats",
    
    # Константы и енумы
    "DownloadStatus",
    "UserType",
    "Platform",
    "FileStatus",
    "AdminRole",
    "AdminPermission",
    "BroadcastStatus",
    "BroadcastTargetType",
    "PaymentStatus",
    "PaymentMethod",
    "SubscriptionPlan",
    "Currency",
    "EventType",
    
    # Утилитарные функции
    "get_model_fields",
    "model_to_dict_safe",
    "bulk_create_or_update",
    "track_user_event",
    "track_download_event", 
    "track_payment_event",
]

# Метаданные пакета
MODEL_VERSION = "2.1.0"
SCHEMA_VERSION = "1.0"

# Список всех таблиц для миграций
TABLES = [
    "users",
    "download_batches",
    "download_tasks",
    "required_channels",
    "admin_users",
    "broadcast_messages", 
    "payments",
    "analytics_events",
    "daily_stats",
]

# Зависимости между моделями для правильного порядка создания/удаления
TABLE_DEPENDENCIES = {
    "users": [],
    "admin_users": [],
    "required_channels": [],
    "download_batches": ["users"],
    "download_tasks": ["users", "download_batches"],
    "broadcast_messages": ["admin_users"],
    "payments": ["users"],
    "analytics_events": ["users", "admin_users", "download_tasks", "download_batches", "payments", "broadcast_messages"],
    "daily_stats": [],
}

def get_models_in_dependency_order():
    """
    Возвращает модели в порядке их зависимостей для создания
    """
    models_map = {
        "users": User,
        "admin_users": AdminUser,
        "required_channels": RequiredChannel,
        "download_batches": DownloadBatch,
        "download_tasks": DownloadTask,
        "broadcast_messages": BroadcastMessage,
        "payments": Payment,
        "analytics_events": AnalyticsEvent,
        "daily_stats": DailyStats,
    }
    
    # Топологическая сортировка
    ordered_tables = []
    processed = set()
    
    def process_table(table):
        if table in processed:
            return
        
        # Сначала обрабатываем зависимости
        for dependency in TABLE_DEPENDENCIES[table]:
            process_table(dependency)
        
        ordered_tables.append(table)
        processed.add(table)
    
    for table in TABLES:
        process_table(table)
    
    return [models_map[table] for table in ordered_tables]

def get_model_by_table_name(table_name: str):
    """
    Получить модель по имени таблицы
    """
    models_map = {
        "users": User,
        "admin_users": AdminUser,
        "required_channels": RequiredChannel,
        "download_batches": DownloadBatch,
        "download_tasks": DownloadTask,
        "broadcast_messages": BroadcastMessage,
        "payments": Payment,
        "analytics_events": AnalyticsEvent,
        "daily_stats": DailyStats,
    }
    return models_map.get(table_name)

# Валидация импортов при загрузке модуля
def _validate_models():
    """Проверяет что все модели корректно загружены"""
    required_models = [User, DownloadBatch, DownloadTask, RequiredChannel, 
                      AdminUser, BroadcastMessage, Payment, AnalyticsEvent, DailyStats]
    
    for model in required_models:
        if not hasattr(model, '__tablename__'):
            raise ImportError(f"Model {model.__name__} is not properly configured")
        
        if not hasattr(model, '__table__'):
            raise ImportError(f"Model {model.__name__} table is not created")

# Запускаем валидацию при импорте
try:
    _validate_models()
except Exception as e:
    import warnings
    warnings.warn(f"Models validation failed: {e}", ImportWarning)