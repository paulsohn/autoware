"""Keep experiment adaptations in copied source trees, outside component builds."""

def _copy_tree(ctx, source, destination):
    pending = [(source, destination)]
    # Starlark forbids recursion. The selected include trees are shallow;
    # fail explicitly if their structure ever exceeds this traversal bound.
    for _ in range(32):
        if not pending:
            break
        following = []
        for directory, prefix in pending:
            for path in directory.readdir():
                output = prefix + "/" + path.basename
                if path.is_dir:
                    following.append((path, output))
                else:
                    ctx.file(output, ctx.read(path), executable = False)
        pending = following
    if pending:
        fail("Experiment include tree exceeds 32 directory levels")

def _crop_fixture_impl(ctx):
    wrapper = ctx.path(ctx.attr.wrapper_header).dirname
    preprocessor = ctx.path(ctx.attr.filter_source).dirname.dirname
    _copy_tree(ctx, wrapper, "wrapper/autoware/agnocast_wrapper")
    _copy_tree(ctx, preprocessor.get_child("include"), "include")
    for source in ["src/filter.cpp", "src/crop_box_filter/crop_box_filter_node.cpp"]:
        ctx.file(source, ctx.read(preprocessor.get_child(source)), executable = False)
    ctx.patch(ctx.path(ctx.attr.crop_patch), strip = 1)
    # This patch is rooted at the wrapper include prefix.
    ctx.file("autoware/agnocast_wrapper/publisher.hpp", ctx.read(ctx.path(ctx.attr.wrapper_header)), executable = False)
    ctx.patch(ctx.path(ctx.attr.publisher_patch), strip = 1)
    ctx.file("wrapper/autoware/agnocast_wrapper/publisher.hpp", ctx.read("autoware/agnocast_wrapper/publisher.hpp"), executable = False)
    ctx.file("buffer_io.hpp", ctx.read(ctx.attr.buffer_header), executable = False)
    ctx.file("BUILD.bazel", ctx.read(ctx.attr.build_file), executable = False)

crop_fixture = repository_rule(
    implementation = _crop_fixture_impl,
    local = True,
    attrs = {
        "wrapper_header": attr.label(mandatory = True, allow_single_file = True),
        "filter_source": attr.label(mandatory = True, allow_single_file = True),
        "crop_patch": attr.label(mandatory = True, allow_single_file = True),
        "publisher_patch": attr.label(mandatory = True, allow_single_file = True),
        "build_file": attr.label(mandatory = True, allow_single_file = True),
        "buffer_header": attr.label(mandatory = True, allow_single_file = True),
    },
)
