from django import template

register = template.Library()
LABELS = {
    "idea": "Fikir", "planned": "Planlandı", "active": "Aktif", "paused": "Beklemede",
    "completed": "Tamamlandı", "archived": "Arşivde", "preparing": "Hazırlanıyor",
    "ready": "Hazır", "submitted": "Gönderildi", "approved": "Onaylandı", "returned": "İade edildi",
    "draft": "Taslak", "accepted": "Kabul edildi", "rejected": "Reddedildi",
    "revision_required": "Revizyon istendi", "in_progress": "Sürüyor", "cancelled": "İptal edildi",
    "identified": "Belirlendi", "contacted": "İletişime geçildi", "materials_sent": "Materyal gönderildi",
    "meeting": "Görüşme", "proposal": "Teklif", "won": "Kazanıldı", "lost": "Kaybedildi",
    "invited": "Davet edildi", "started": "Başladı", "withdrawn": "Çekildi",
    "new": "Yeni", "reviewing": "İnceleniyor", "quoted": "Teklif verildi",
}


@register.filter
def state_label(value):
    return LABELS.get(value, value)
