from django import template

register = template.Library()
LABELS = {
    "admin": "Yönetici", "finance": "Finans", "project_manager": "Proje yöneticisi",
    "member": "Ekip üyesi", "sales": "Satış", "client": "Müşteri", "tester": "Testçi",
    "manager": "Proje yöneticisi", "client_viewer": "Müşteri izleyicisi", "client_approver": "Müşteri onaycısı",
    "owned_mobile": "Mobil oyun", "owned_steam": "Steam oyunu", "client_codev": "Müşteri ortak geliştirme",
    "android": "Android", "ios": "iOS", "steam": "Steam", "web": "Web", "other": "Diğer",
    "todo": "Yapılacak", "blocked": "Engelli", "done": "Tamamlandı", "low": "Düşük",
    "normal": "Normal", "high": "Yüksek", "urgent": "Acil", "void": "İptal",
    "external_service": "Dış hizmet", "license": "Lisans", "equipment": "Ekipman",
    "travel": "Seyahat", "other_external": "Diğer dış gider",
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


@register.filter
def activity_label(action):
    return {
        "core.project_state": "Proje durumu değiştirildi",
        "core.create_project": "Proje oluşturuldu",
        "core.edit_project": "Proje düzenlendi",
        "core.task": "Görev kaydedildi",
        "core.edit_studio": "Stüdyo güncellendi",
        "core.membership": "Üyelik güncellendi",
        "time.approve": "Çalışma kaydı onaylandı",
        "time.return": "Çalışma kaydı iade edildi",
        "contracts.submit": "Teslimat gönderildi",
        "contracts.decide": "Müşteri kararı kaydedildi",
        "crm.party_create": "Firma oluşturuldu",
        "qa.invite": "Test daveti gönderildi",
    }.get(action, action)


@register.filter
def column_at(columns, index):
    return columns[index] if index < len(columns) else ""
