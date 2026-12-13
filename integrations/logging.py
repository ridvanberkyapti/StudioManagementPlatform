import logging


class CallbackPrivacy(logging.Filter):
    def filter(self, record):
        # Django's development access log contains the entire request target.
        if "/giris/google/donus/" in record.getMessage():
            record.msg = "Google giriş dönüşü"
            record.args = ()
        return True
