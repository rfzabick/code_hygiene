# User code with violation - "settings" is user-defined
class Settings:
    pass

settings = Settings()
config = settings.database.connection.url()
