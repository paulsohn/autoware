# matplotlibcpp17

Header-only plotting API used by the goal-planner examples. The local module
pins upstream revision `4d025b5975b701598fce8487cd8feaf82eb5923f` and its archive
hash. Root selects this provider through its local override. Python headers,
the embedding library and Matplotlib come from the selected Bazel providers.
This is a separate C++ frontend to Python Matplotlib, not Matplotlib's internal
native backend. The Matplotlib wheel already includes its compiled extensions.

Depend on `@matplotlibcpp17` from an ordinary `cc_library` or `cc_binary`.
The provider exports headers and embedding link dependencies, without a custom
executable/test rule family. Consumers own Python runtime initialization and
their Matplotlib dependency through standard `rules_python` declarations.

`@matplotlibcpp17//:render_test` executes the native test fixture with the
declared Python runtime, Matplotlib, the Agg backend and a fresh cache. It
forwards an output filename and checks a nonempty rendered PNG. Interactive
consumers choose their own backend and resource providers.
