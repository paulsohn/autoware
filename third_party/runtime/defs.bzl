"""Publish declared native runtime libraries at executable runfiles' lib prefix."""

def _runtime_libraries_impl(ctx):
    symlinks = {}
    files = []
    links = []
    runfiles = []
    for target in ctx.attr.libraries:
        inherited = target[DefaultInfo].default_runfiles
        runfiles.append(inherited)
        links.extend([(link.path, link.target_file) for link in inherited.symlinks.to_list()])
        for file in target[DefaultInfo].files.to_list():
            names = [file.basename] + ctx.attr.sonames.get(file.basename, [])
            links.extend([("lib/" + name, file) for name in names])
            files.append(file)
    for path, file in links:
        if path in symlinks and symlinks[path] != file:
            fail("Conflicting runtime library: " + path)
        symlinks[path] = file
    return [DefaultInfo(
        files = depset(files),
        runfiles = ctx.runfiles(symlinks = symlinks).merge_all(runfiles),
    )]

runtime_libraries = rule(
    implementation = _runtime_libraries_impl,
    attrs = {
        "libraries": attr.label_list(allow_files = True),
        "sonames": attr.string_list_dict(),
    },
)
