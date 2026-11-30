# matplotlibcpp17

Header-only plotting API used by the goal-planner examples. The local module
pins upstream revision `4d025b5975b701598fce8487cd8feaf82eb5923f` and its archive
hash. Root selects this provider through its local override. Python headers,
the embedding library and Matplotlib come from the selected Bazel providers.

Use `matplotlib_cc_binary` for native programs that embed this API. The public
command starts with the declared Python runtime, resolves its native binary
through runfiles and passes that runtime's prefix and import paths to the
embedded interpreter. It disables user-site imports. The generated main retains
the native path when the command is executed through an installed index or a
subprocess, where `py_binary.args` defaults do not apply.

`@matplotlibcpp17//:render_test` executes the public command in the sandbox with
the Agg backend, forwards an output filename, and checks a nonempty rendered
PNG. Interactive consumers choose their own backend and resource providers.
