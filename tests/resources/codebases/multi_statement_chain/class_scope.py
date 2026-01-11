# Multi-statement chain inside class body scope
# Should detect violation at c.method() (resolves to foo.bar.baz.method, chain length 4)


class MyClass:
    # Class-level multi-statement chain
    b = foo.bar
    c = b.baz
    c.method()  # violation: chain length 4


class AnotherClass:
    # No violation - chain length 2
    x = obj.prop
    x.do_something()
