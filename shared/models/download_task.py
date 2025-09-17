"""
VideoBot Pro - Download Task Model
Модель для отдельной задачи скачивания видео
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    BigInteger, String, Integer, Boolean, DateTime, 
    Text, JSON, ForeignKey, Index, CheckConstraint, Float
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from urllib.parse import urlparse

from .base import BaseModel, DownloadStatus, Platform


class DownloadTask(BaseModel):
    """
    Модель отдельной задачи скачивания видео
    
    Представляет собой одну ссылку внутри batch'а или отдельное скачивание
    """
    
    __tablename__ = "download_tasks"
    
    # Связи с другими сущностями
    batch_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("download_batches.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="ID batch'а (если задача является частью группового скачивания)"
    )
    
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID пользователя"
    )
    
    telegram_user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        index=True,
        comment="Telegram ID пользователя"
    )
    
    # Основные данные задачи
    task_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        comment="Уникальный идентификатор задачи"
    )
    
    original_url: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Оригинальная URL для скачивания"
    )
    
    cleaned_url: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Очищенная URL (без tracking параметров)"
    )
    
    platform: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
        comment="Платформа видео: youtube, tiktok, instagram"
    )
    
    # Статус и прогресс
    status: Mapped[str] = mapped_column(
        String(20),
        default=DownloadStatus.PENDING,
        nullable=False,
        index=True,
        comment="Статус задачи"
    )
    
    progress_percent: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Прогресс скачивания в процентах (0-100)"
    )
    
    # Временные метки
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Время начала скачивания"
    )
    
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Время завершения скачивания"
    )
    
    # Информация о видео (извлекается из API)
    video_title: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Заголовок видео"
    )
    
    video_description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Описание видео"
    )
    
    video_author: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        comment="Автор видео"
    )
    
    video_duration_seconds: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Длительность видео в секундах"
    )
    
    video_views: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Количество просмотров"
    )
    
    video_likes: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Количество лайков"
    )
    
    video_upload_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Дата загрузки оригинального видео"
    )
    
    # Параметры скачивания
    requested_quality: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="Запрошенное качество: auto, 480p, 720p, 1080p, 4K"
    )
    
    actual_quality: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="Фактическое качество скачанного файла"
    )
    
    format_preference: Mapped[str] = mapped_column(
        String(10),
        default="mp4",
        comment="Предпочтительный формат"
    )
    
    # Информация о файле
    file_name: Mapped[Optional[str]] = mapped_column(
        String(300),
        nullable=True,
        comment="Имя скачанного файла"
    )
    
    file_size_bytes: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Размер файла в байтах"
    )
    
    file_format: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        comment="Формат файла (mp4, webm, etc.)"
    )
    
    # CDN и доставка
    local_file_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Путь к локальному файлу"
    )
    
    cdn_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="URL файла в CDN"
    )
    
    direct_download_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Прямая ссылка для скачивания"
    )
    
    thumbnail_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="URL превью изображения"
    )
    
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="Срок истечения доступности файла"
    )
    
    # Обработка и worker
    worker_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="ID worker'а, обрабатывающего задачу"
    )
    
    celery_task_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="ID Celery задачи"
    )
    
    download_method: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Метод скачивания (yt-dlp, api, etc.)"
    )
    
    # Ошибки и повторы
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Сообщение об ошибке"
    )
    
    error_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Код ошибки"
    )
    
    retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Количество попыток повторного скачивания"
    )
    
    max_retries: Mapped[int] = mapped_column(
        Integer,
        default=3,
        comment="Максимальное количество повторов"
    )
    
    # Метаданные и дополнительная информация
    metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        default=dict,
        comment="Дополнительные метаданные"
    )
    
    download_options: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        default=dict,
        comment="Опции скачивания для downloader'а"
    )
    
    # Аналитика
    processing_time_seconds: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Время обработки в секундах"
    )
    
    download_speed_mbps: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Скорость скачивания в Мбит/с"
    )
    
    # Уведомления
    notification_sent: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Отправлено ли уведомление пользователю"
    )
    
    telegram_file_id: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        comment="file_id файла в Telegram (для повторного использования)"
    )
    
    # Priority и ordering
    priority: Mapped[int] = mapped_column(
        Integer,
        default=5,
        comment="Приоритет задачи (1-10)"
    )
    
    order_in_batch: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Порядок в batch'е"
    )
    
    # Relationships
    batch = relationship("DownloadBatch", back_populates="download_tasks")
    user = relationship("User", back_populates="download_tasks")
    
    # Constraints и индексы
    __table_args__ = (
        CheckConstraint(
            status.in_(DownloadStatus.ALL),
            name='check_task_status'
        ),
        CheckConstraint(
            platform.in_(Platform.ALL),
            name='check_platform_valid'
        ),
        CheckConstraint(
            'progress_percent >= 0 AND progress_percent <= 100',
            name='check_progress_range'
        ),
        CheckConstraint(
            'file_size_bytes >= 0',
            name='check_file_size_positive'
        ),
        CheckConstraint(
            'retry_count >= 0',
            name='check_retry_count_positive'
        ),
        CheckConstraint(
            'max_retries >= 0',
            name='check_max_retries_positive'
        ),
        CheckConstraint(
            'priority >= 1 AND priority <= 10',
            name='check_priority_range'
        ),
        # Оптимизированные индексы
        Index('idx_task_user_status', user_id, status),
        Index('idx_task_batch_order', batch_id, order_in_batch),
        Index('idx_task_status_created', status, created_at),
        Index('idx_task_platform_status', platform, status),
        Index('idx_task_expires_at', expires_at),
        Index('idx_task_priority_status', priority, status),
    )
    
    def __repr__(self) -> str:
        return f"<DownloadTask(id={self.id}, task_id='{self.task_id}', url='{self.original_url[:50]}...', status='{self.status}')>"
    
    @property
    def file_size_mb(self) -> float:
        """Размер файла в мегабайтах"""
        if not self.file_size_bytes:
            return 0.0
        return self.file_size_bytes / (1024 * 1024)
    
    @property
    def is_completed(self) -> bool:
        """Завершена ли задача"""
        return self.status == DownloadStatus.COMPLETED
    
    @property
    def is_failed(self) -> bool:
        """Провалилась ли задача"""
        return self.status == DownloadStatus.FAILED
    
    @property
    def is_processing(self) -> bool:
        """Обрабатывается ли задача"""
        return self.status == DownloadStatus.PROCESSING
    
    @property
    def can_retry(self) -> bool:
        """Можно ли повторить задачу"""
        return self.retry_count < self.max_retries and self.is_failed
    
    @property
    def is_expired(self) -> bool:
        """Истек ли срок доступности файла"""
        if not self.expires_at:
            return False
        return datetime.utcnow() > self.expires_at
    
    @property
    def domain(self) -> str:
        """Извлечь домен из URL"""
        try:
            return urlparse(self.original_url).netloc
        except:
            return "unknown"
    
    @property
    def duration_formatted(self) -> str:
        """Отформатированная длительность видео"""
        if not self.video_duration_seconds:
            return "Unknown"
        
        minutes, seconds = divmod(self.video_duration_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"
    
    @classmethod
    def create_from_url(cls, url: str, user_id: int, telegram_user_id: int, **kwargs) -> 'DownloadTask':
        """Создать задачу из URL"""
        # Определяем платформу по URL
        platform = cls._detect_platform(url)
        
        # Генерируем уникальный task_id
        import uuid
        task_id = f"task_{uuid.uuid4().hex[:16]}"
        
        return cls(
            task_id=task_id,
            original_url=url,
            cleaned_url=cls._clean_url(url),
            platform=platform,
            user_id=user_id,
            telegram_user_id=telegram_user_id,
            **kwargs
        )
    
    @staticmethod
    def _detect_platform(url: str) -> str:
        """Определить платформу по URL"""
        url_lower = url.lower()
        
        if 'youtube.com' in url_lower or 'youtu.be' in url_lower:
            return Platform.YOUTUBE
        elif 'tiktok.com' in url_lower or 'vm.tiktok.com' in url_lower:
            return Platform.TIKTOK
        elif 'instagram.com' in url_lower:
            return Platform.INSTAGRAM
        else:
            return "unknown"
    
    @staticmethod
    def _clean_url(url: str) -> str:
        """Очистить URL от tracking параметров"""
        try:
            parsed = urlparse(url)
            # Убираем общие tracking параметры
            tracking_params = [
                'utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term',
                'fbclid', 'gclid', 'ref', 'source', 'campaign'
            ]
            
            if parsed.query:
                from urllib.parse import parse_qs, urlencode
                params = parse_qs(parsed.query)
                cleaned_params = {k: v for k, v in params.items() if k not in tracking_params}
                cleaned_query = urlencode(cleaned_params, doseq=True)
                return f"{parsed.scheme}://{parsed.netloc}{parsed.path}{'?' + cleaned_query if cleaned_query else ''}"
            
            return url
        except:
            return url
    
    def start_processing(self, worker_id: str = None, celery_task_id: str = None):
        """Начать обработку задачи"""
        self.status = DownloadStatus.PROCESSING
        self.started_at = datetime.utcnow()
        self.progress_percent = 0
        
        if worker_id:
            self.worker_id = worker_id
        if celery_task_id:
            self.celery_task_id = celery_task_id
    
    def update_progress(self, percent: int):
        """Обновить прогресс выполнения"""
        self.progress_percent = max(0, min(100, percent))
    
    def set_video_info(self, title: str = None, author: str = None, duration: int = None, 
                       views: int = None, likes: int = None, upload_date: datetime = None,
                       description: str = None, thumbnail_url: str = None):
        """Установить информацию о видео"""
        if title:
            self.video_title = title[:500]  # Ограничиваем длину
        if author:
            self.video_author = author[:200]
        if duration:
            self.video_duration_seconds = duration
        if views:
            self.video_views = views
        if likes:
            self.video_likes = likes
        if upload_date:
            self.video_upload_date = upload_date
        if description:
            self.video_description = description
        if thumbnail_url:
            self.thumbnail_url = thumbnail_url
    
    def set_file_info(self, file_name: str, file_size: int, file_format: str, 
                      actual_quality: str = None, local_path: str = None):
        """Установить информацию о файле"""
        self.file_name = file_name
        self.file_size_bytes = file_size
        self.file_format = file_format
        if actual_quality:
            self.actual_quality = actual_quality
        if local_path:
            self.local_file_path = local_path
    
    def set_cdn_info(self, cdn_url: str, direct_url: str = None, expires_hours: int = 24):
        """Установить информацию о CDN"""
        self.cdn_url = cdn_url
        if direct_url:
            self.direct_download_url = direct_url
        self.expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
    
    def complete_successfully(self):
        """Завершить задачу успешно"""
        self.status = DownloadStatus.COMPLETED
        self.completed_at = datetime.utcnow()
        self.progress_percent = 100
        
        if self.started_at:
            delta = self.completed_at - self.started_at
            self.processing_time_seconds = int(delta.total_seconds())
            
            # Рассчитываем скорость скачивания
            if self.file_size_bytes and delta.total_seconds() > 0:
                mbps = (self.file_size_bytes * 8) / (delta.total_seconds() * 1000000)
                self.download_speed_mbps = round(mbps, 2)
    
    def fail_with_error(self, error_message: str, error_code: str = None):
        """Пометить задачу как провалившуюся"""
        self.status = DownloadStatus.FAILED
        self.completed_at = datetime.utcnow()
        self.error_message = error_message
        if error_code:
            self.error_code = error_code
    
    def retry_task(self):
        """Подготовить задачу к повтору"""
        if not self.can_retry:
            raise ValueError("Task cannot be retried")
        
        self.retry_count += 1
        self.status = DownloadStatus.PENDING
        self.progress_percent = 0
        self.started_at = None
        self.completed_at = None
        self.error_message = None
        self.error_code = None
    
    def extend_expiration(self, hours: int):
        """Продлить срок доступности"""
        if self.expires_at:
            self.expires_at += timedelta(hours=hours)
        else:
            self.expires_at = datetime.utcnow() + timedelta(hours=hours)
    
    def to_user_dict(self) -> Dict[str, Any]:
        """Представление для пользователя"""
        return {
            'task_id': self.task_id,
            'url': self.original_url,
            'platform': self.platform,
            'status': self.status,
            'progress': self.progress_percent,
            'title': self.video_title,
            'author': self.video_author,
            'duration': self.duration_formatted,
            'file_size_mb': round(self.file_size_mb, 2) if self.file_size_mb else None,
            'quality': self.actual_quality,
            'cdn_url': self.cdn_url,
            'direct_url': self.direct_download_url,
            'thumbnail': self.thumbnail_url,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'error': self.error_message if self.is_failed else None
        }