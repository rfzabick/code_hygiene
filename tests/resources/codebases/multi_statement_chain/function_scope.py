# Multi-statement chain inside function scope
# Should detect violation at c.method() (resolves to foo.bar.baz.method, chain length 4)


def process_data():
    b = foo.bar
    c = b.baz
    c.method()  # violation: chain length 4


def another_function():
    # No violation - chain length 2
    x = obj.prop
    x.do_something()
