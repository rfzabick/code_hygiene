# One violation with root "Repository" (user-defined class)
class Repository:
    pass

repo = Repository()
repo.query.filter.first()
