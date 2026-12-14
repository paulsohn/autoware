"""Bazel entry point with selectable native and ROS executors."""

load("@rclcpp_components//:defs.bzl", "rclcpp_components_register_nodes")
load("@rosdistro//ament:defs.bzl", "register_ament_resource")
load("@rosdistro//cc:defs.bzl", "collect_transitive_dynamic_deps")
load("@rules_cc//cc:defs.bzl", "cc_binary")
load("@rules_cc//cc/common:cc_shared_library_info.bzl", "CcSharedLibraryInfo")

def _main_impl(ctx):
    library = ctx.attr.component[CcSharedLibraryInfo].linker_input.libraries[0].dynamic_library
    output = ctx.actions.declare_file(ctx.label.name + ".cpp")
    ctx.actions.expand_template(
        template = ctx.file._template,
        output = output,
        substitutions = {
            "@_AWR_node@": ctx.attr.node_name,
            "@_AWR_component@": ctx.attr.plugin,
            "@_AWR_library_name@": library.basename,
            "@_AWR_native_executor_type@": "CallbackIsolatedExecutor" if ctx.attr.agnocast_executor == "callback_isolated" else "rclcpp::executors::SingleThreadedExecutor",
            "@_AWR_ros2_executor_type@": "rclcpp::executors::" + ctx.attr.ros2_executor,
        },
    )
    return [DefaultInfo(files = depset([output]))]

_node_main = rule(
    implementation = _main_impl,
    attrs = {
        "component": attr.label(mandatory = True, providers = [CcSharedLibraryInfo]),
        "agnocast_executor": attr.string(
            default = "callback_isolated",
            values = ["callback_isolated", "single_threaded"],
        ),
        "plugin": attr.string(mandatory = True),
        "node_name": attr.string(mandatory = True),
        "ros2_executor": attr.string(
            default = "SingleThreadedExecutor",
            values = ["SingleThreadedExecutor", "MultiThreadedExecutor"],
        ),
        "_template": attr.label(
            default = Label(":templates/node_main_rmw.cpp.in"),
            allow_single_file = True,
        ),
    },
)

def autoware_agnocast_node(name, component, plugin, package_name, data = [], ros2_executor = "SingleThreadedExecutor", agnocast_only = True, binary_rule = cc_binary, agnocast_executor = "callback_isolated"):
    """Use the selected native executor and ROS executor fallback.

    agnocast_only is accepted for existing declarations. Both modes load ROS components.
    Set agnocast_executor="single_threaded" for the native single-threaded executor.
    Set binary_rule for a command that needs a declared native SDK launcher.
    Emits <name>_components and <name>_plugin for the caller's ament index.
    """
    rclcpp_components_register_nodes(
        name = name + "_components",
        component = component,
        plugins = [plugin],
    )
    register_ament_resource(
        name = name + "_plugin",
        category = "autoware_node_plugins",
        package_name = package_name + "__" + name,
        content = plugin + ";rmw",
    )
    _node_main(
        name = name + "_main",
        node_name = name,
        ros2_executor = ros2_executor,
        agnocast_executor = agnocast_executor,
        component = component,
        plugin = plugin,
    )
    collect_transitive_dynamic_deps(
        name = name + "_dynamic_deps",
        dynamic_deps = [component, Label("@callback_isolated_executor//:callback_isolated_executor"), Label("@rosdistro//cc:glog")],
    )
    binary_rule(
        name = name,
        srcs = [":" + name + "_main"],
        data = data,
        dynamic_deps = [":" + name + "_dynamic_deps"],
        deps = [
            Label(":autoware_agnocast_wrapper_library"),
            Label("@callback_isolated_executor//:executor_library"),
            Label("@class_loader//:class_loader_library"),
            Label("@rclcpp_components//:rclcpp_components_library"),
            Label("@rosdistro//cc:glog_library"),
        ],
    )
