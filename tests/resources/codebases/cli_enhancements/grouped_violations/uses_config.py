# Multiple violations with root "Config" (user-defined class)
class Config:
    pass

config = Config()
config.settings.database.url()
config.settings.cache.timeout()
config.settings.logging.level()
