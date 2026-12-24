import logging


class CallbackPrivacy(logging.Filter):
    def filter(self, record):
        # Django's development access log contains the entire request target.
        message = record.getMessage()
        if "/giris/google/donus/" in message:
            record.msg = "Google giriş dönüşü"
            record.args = ()
        elif "/giris/github/donus/" in message:
            record.msg = "GitHub giriş dönüşü"
            record.args = ()
        elif "/giris/discord/donus/" in message:
            record.msg = "Discord giriş dönüşü"
            record.args = ()
        elif "/studyo/drive/donus/" in message:
            record.msg = "Google Drive bağlantı dönüşü"
            record.args = ()
        return True
