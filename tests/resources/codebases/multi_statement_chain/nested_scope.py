# Multi-statement chain inside nested scope (method inside class)
# Should detect violation at c.method() (resolves to foo.bar.baz.method, chain length 4)


class MyClass:
    def process(self):
        b = foo.bar
        c = b.baz
        c.method()  # violation: chain length 4

    def another_method(self):
        # No violation - chain length 2
        x = obj.prop
        x.do_something()


class OuterClass:
    class InnerClass:
        def nested_method(self):
            # Deeply nested violation
            a = x.y
            b = a.z
            b.call()  # violation: chain length 4
