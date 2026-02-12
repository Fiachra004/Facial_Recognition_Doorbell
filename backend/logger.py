from datetime import datetime

# Basic logging for program


class LogLevel:
    DEBUG = 1
    INFO = 2
    WARNING = 3
    ERROR = 4
    CRITICAL = 5


class Logger:
    log_level = LogLevel.INFO

    def __new__(cls):
        raise TypeError("Logger is a static class!")

    @classmethod
    def set_log_level(cls, level):
        cls.log_level = level

    @classmethod
    def current_time(cls):
        return datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")

    @classmethod
    def debug(cls, message):
        if cls.log_level <= LogLevel.DEBUG:
            print(Logger.current_time(), "[DEBUG]", message)

    @classmethod
    def info(cls, message):
        if cls.log_level <= LogLevel.INFO:
            print(Logger.current_time(), "[INFO]", message)

    @classmethod
    def warning(cls, message):
        if cls.log_level <= LogLevel.WARNING:
            print(Logger.current_time(), "[WARNING]", message)

    @classmethod
    def error(cls, message):
        if cls.log_level <= LogLevel.ERROR:
            print(Logger.current_time(), "[ERROR]", message)

    @classmethod
    def critical(cls, message):
        if cls.log_level <= LogLevel.CRITICAL:
            print(Logger.current_time(), "[CRITICAL]", message)
