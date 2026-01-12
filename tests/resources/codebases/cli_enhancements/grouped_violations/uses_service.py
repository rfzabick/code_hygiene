# Two violations with root "Service" (user-defined class)
class Service:
    pass

service = Service()
service.client.connection.open()
service.client.connection.close()
