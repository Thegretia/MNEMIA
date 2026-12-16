from enum import StrEnum


class AccountStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    DISABLED = "disabled"


class PublicationStatus(StrEnum):
    NEEDS_REVIEW = "needs_review"
    PUBLISHED = "published"
    UNPUBLISHED = "unpublished"
    ARCHIVED = "archived"


class AccessLevel(StrEnum):
    NORMAL = "normal"
    CONFIDENTIAL = "confidential"
    EMBARGOED = "embargoed"


class ReviewStatus(StrEnum):
    NOT_REVIEWED = "not_reviewed"
    APPROVED = "approved"
    NEEDS_CORRECTION = "needs_correction"
    REJECTED = "rejected"


class ParticipantType(StrEnum):
    AUTHOR = "author"
    SUPERVISOR = "supervisor"


class DocumentKind(StrEnum):
    MEMORY_PDF = "memory_pdf"
    COVER_IMAGE = "cover_image"
    SEARCH_PAGE = "search_page"


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    READY = "ready"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class JobType(StrEnum):
    MEMORY_IMPORT = "memory_import"
    PAGE_SEARCH = "page_search"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    NOT_RECOGNIZED = "not_recognized"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BatchStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ChatMessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
