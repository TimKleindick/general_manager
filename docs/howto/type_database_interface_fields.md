# Omit redundant Django field annotations with MyPy

A `DatabaseInterface` contains Django field **declarations**, not model
instances. Its manager still declares the type callers see, such as
`todo: Todo` or `seen_at: datetime | None`. Some Django stub versions cannot
infer generic parameters from a schema declaration and require a second,
uninformative annotation (for example `ForeignKey[object, object]`).

Enable the optional plugin in the consumer's existing MyPy configuration:

```toml
[tool.mypy]
plugins = ["general_manager.mypy_plugin"]
```

With the plugin enabled, write ordinary Django declarations inside the interface:

```python
class Interface(DatabaseInterface):
    todo = models.ForeignKey("todo.Todo", on_delete=models.CASCADE)
    seen_at = models.DateTimeField(null=True, blank=True)
```

Use a normal MyPy import mode so the real `DatabaseInterface` base is resolved.
If your project uses `follow_imports = "skip"`, allow these modules to be
followed without reporting their internal diagnostics:

```toml
[[tool.mypy.overrides]]
module = [
  "general_manager.interface",
  "general_manager.interface.interfaces",
  "general_manager.interface.interfaces.database",
  "general_manager._types.interface",
]
follow_imports = "silent"
```

Add the plugin to (rather than replace) any existing plugin list. If another
plugin handles the same constructor, MyPy's plugin ordering applies.

The hook is limited to inferred Django field constructors in the class body of
`DatabaseInterface` subclasses. It preserves constructor validation, explicit
type arguments, and type arguments MyPy already inferred; it does not change
ordinary Django models, runtime behavior, or manager-side field types.
