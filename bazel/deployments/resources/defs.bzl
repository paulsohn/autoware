"""Partition explicitly selected indexed assets from a product's runfiles."""

load("@rosdistro//ament:ament_index.bzl", "AmentIndexInfo")
load("@rules_pkg//pkg:providers.bzl", "PackageFilesInfo")

def _asset_files(targets):
    files = {}
    for target in targets:
        info = target[AmentIndexInfo]
        if not info.package_name.endswith("_asset"):
            fail("Only deployment _asset packages may be separated; models stay software-owned")
        for path, file in info.symlinks.items():
            if not (path.startswith("share/" + info.package_name + "/") or path == "share/ament_index/resource_index/packages/" + info.package_name):
                fail("Asset must contain only its package share and package marker: " + path)
            if path in files and files[path] != file:
                fail("Conflicting asset path: " + path)
            files[path] = file
    return files

def _asset_prefix_impl(ctx):
    files = _asset_files(ctx.attr.assets)
    return [
        DefaultInfo(files = depset(files.values())),
        PackageFilesInfo(dest_src_map = files, attributes = {"mode": "0644"}),
    ]

asset_prefix = rule(
    implementation = _asset_prefix_impl,
    attrs = {"assets": attr.label_list(mandatory = True, providers = [AmentIndexInfo])},
)

def _software_runtime_impl(ctx):
    source = ctx.attr.product[DefaultInfo]
    assets = _asset_files(ctx.attr.assets)
    excluded = {file.path: True for file in assets.values()}
    original = source.default_runfiles
    symlinks = {entry.path: entry.target_file for entry in original.symlinks.to_list() if entry.target_file.path not in excluded}
    present = {entry.path: True for entry in original.symlinks.to_list()}
    for path in assets:
        if path not in present:
            fail("Selected asset is not in the product's indexed closure: " + path)
    root_symlinks = {entry.path: entry.target_file for entry in original.root_symlinks.to_list() if entry.target_file.path not in excluded}
    mapping = source.files_to_run.repo_mapping_manifest
    if mapping:
        root_symlinks["_repo_mapping"] = mapping
    empty = ctx.actions.declare_file(ctx.label.name + ".empty")
    ctx.actions.write(empty, "")
    for path in original.empty_filenames.to_list():
        root_symlinks[path] = empty
    return [DefaultInfo(
        files = source.files,
        runfiles = ctx.runfiles(
            files = [file for file in original.files.to_list() if file.path not in excluded],
            symlinks = symlinks,
            root_symlinks = root_symlinks,
        ),
    )]

software_runtime = rule(
    implementation = _software_runtime_impl,
    attrs = {
        "product": attr.label(mandatory = True),
        "assets": attr.label_list(mandatory = True, providers = [AmentIndexInfo]),
    },
)
