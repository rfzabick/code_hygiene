# Multiline expression with user-defined root
class DataObject:
    pass

obj = DataObject()
result = (
    obj.first
    .second
    .third()
)
