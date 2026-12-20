from django.db.models import TextChoices


class Role(TextChoices):
    ADMIN = "admin"
    FINANCE = "finance"
    PROJECT_MANAGER = "project_manager"
    MEMBER = "member"
    SALES = "sales"
    CLIENT = "client"
    TESTER = "tester"


class PartyKind(TextChoices):
    CLIENT = "client"
    PUBLISHER = "publisher"
    SUPPLIER = "supplier"
    STUDIO = "studio"
    OTHER = "other"


class ProjectKind(TextChoices):
    OWNED_MOBILE = "owned_mobile"
    OWNED_STEAM = "owned_steam"
    CLIENT_CODEV = "client_codev"


class ProjectState(TextChoices):
    IDEA = "idea"
    PLANNED = "planned"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Platform(TextChoices):
    ANDROID = "android"
    IOS = "ios"
    STEAM = "steam"
    WEB = "web"
    OTHER = "other"


class ProjectRole(TextChoices):
    MEMBER = "member"
    MANAGER = "manager"
    CLIENT_VIEWER = "client_viewer"
    CLIENT_APPROVER = "client_approver"


class TaskStatus(TextChoices):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"


class Priority(TextChoices):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class ThemePreset(TextChoices):
    PIKSEL = "piksel", "Piksel Varsayılan (Mor)"
    MAGNA_MATER = "magna_mater", "Magna Mater Editorial (Obsidyen & Magenta)"
    GDA_TECH = "gda_tech", "GDA Tech Hub (Siyah & Neon Mor/Cyan)"
