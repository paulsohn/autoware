// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <QApplication>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QLabel>
#include <QPixmap>
#include <QPushButton>
#include <QTableWidget>
#include <autoware/lanelet2_utils/conversion.hpp>
#include <autoware_lanelet2_extension/regulatory_elements/autoware_traffic_light.hpp>
#include <pluginlib/class_loader.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rosbag2_interfaces/srv/pause.hpp>
#include <rosbag2_interfaces/srv/resume.hpp>
#include <rosbag2_interfaces/srv/set_rate.hpp>
#include <rviz_common/display.hpp>
#include <rviz_common/load_resource.hpp>
#include <rviz_common/panel.hpp>
#include <rviz_common/properties/property.hpp>
#include <rviz_common/render_panel.hpp>
#include <rviz_common/ros_integration/ros_node_abstraction.hpp>
#include <rviz_common/tool.hpp>
#include <rviz_common/view_controller.hpp>
#include <rviz_common/view_manager.hpp>
#include <rviz_common/visualization_manager.hpp>
#include <rviz_rendering/objects/movable_text.hpp>
#include <rviz_rendering/render_window.hpp>

#include <autoware_internal_planning_msgs/msg/scored_candidate_trajectories.hpp>
#include <autoware_perception_msgs/msg/traffic_light_group_array.hpp>
#include <sensor_msgs/point_cloud2_iterator.hpp>
#include <tier4_external_api_msgs/srv/set_preferred_lane.hpp>
#include <tier4_perception_msgs/msg/detected_objects_with_feature.hpp>

#include <OgreCamera.h>
#include <OgreEntity.h>
#include <OgreSceneManager.h>
#include <OgreSceneNode.h>
#include <gtest/gtest.h>
#include <lanelet2_core/LaneletMap.h>
#include <lanelet2_core/utility/Utilities.h>

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <memory>
#include <string>
#include <thread>
#include <vector>

using namespace std::chrono_literals;
namespace
{
class Interaction : public testing::Test
{
protected:
  std::shared_ptr<rviz_common::ros_integration::RosNodeAbstraction> abstraction;
  std::shared_ptr<rclcpp::Node> peer;
  std::unique_ptr<rviz_common::RenderPanel> render;
  std::unique_ptr<rviz_common::VisualizationManager> manager;
  pluginlib::ClassLoader<rviz_common::Panel> panels{"rviz_common", "rviz_common::Panel"};
  pluginlib::ClassLoader<rviz_common::Display> displays{"rviz_common", "rviz_common::Display"};
  pluginlib::ClassLoader<rviz_common::Tool> tools{"rviz_common", "rviz_common::Tool"};

  void SetUp() override
  {
    ASSERT_FALSE(rviz_common::loadPixmap("package://rviz_common/icons/rotate.svg").isNull());
    abstraction =
      std::make_shared<rviz_common::ros_integration::RosNodeAbstraction>("rviz_interaction");
    peer = std::make_shared<rclcpp::Node>("rviz_interaction_peer");
    render = std::make_unique<rviz_common::RenderPanel>();
    render->resize(640, 480);
    render->show();
    QApplication::processEvents();
    render->getRenderWindow()->initialize();
    manager = std::make_unique<rviz_common::VisualizationManager>(
      render.get(), abstraction, nullptr, abstraction->get_raw_node()->get_clock());
    render->initialize(manager.get());
    manager->initialize();
    manager->setFixedFrame("map");
    manager->startUpdate();
  }

  void TearDown() override
  {
    manager.reset();
    render.reset();
    peer.reset();
    abstraction.reset();
    QApplication::processEvents();
  }

  bool wait(const std::function<bool()> & condition, std::chrono::milliseconds timeout = 5s)
  {
    const auto end = std::chrono::steady_clock::now() + timeout;
    do {
      rclcpp::spin_some(peer);
      QApplication::processEvents();
      if (condition()) return true;
      std::this_thread::sleep_for(10ms);
    } while (std::chrono::steady_clock::now() < end);
    return condition();
  }

  static QPushButton * button(QWidget & panel, const QString & text)
  {
    for (auto * item : panel.findChildren<QPushButton *>()) {
      if (item->text() == text) return item;
    }
    return nullptr;
  }

  static void paint(QWidget & widget)
  {
    widget.resize(750, 260);
    widget.show();
    QApplication::processEvents();
    EXPECT_FALSE(widget.grab().isNull());
    if (const auto * output = std::getenv("TEST_UNDECLARED_OUTPUTS_DIR")) {
      EXPECT_TRUE(widget.grab().save(QString::fromStdString(std::string(output) + "/panel.png")));
    }
  }

  static autoware_map_msgs::msg::LaneletMapBin map()
  {
    using namespace lanelet;
    auto line = [](Id id, double y) {
      return LineString3d(
        id, {Point3d(utils::getId(), 0, y, 0), Point3d(utils::getId(), 20, y, 0)});
    };
    Lanelet lane(100, line(101, 2), line(102, -2));
    LineString3d light(200, {Point3d(201, 10, 1, 3), Point3d(202, 10, -1, 3)});
    Point3d bulb(301, 10, 0, 3);
    bulb.attributes()["color"] = "red";
    bulb.attributes()["arrow"] = "circle";
    lane.addRegulatoryElement(
      lanelet::autoware::AutowareTrafficLight::make(
        500, {}, LineStringsOrPolygons3d{light}, {}, {LineString3d(300, {bulb})}));
    LaneletMapConstPtr lanes{utils::createMap(Lanelets{lane}).release()};
    return ::autoware::experimental::lanelet2_utils::to_autoware_map_msgs(lanes);
  }

  void bag()
  {
    using rosbag2_interfaces::srv::Pause;
    using rosbag2_interfaces::srv::Resume;
    using rosbag2_interfaces::srv::SetRate;
    unsigned paused = 0, resumed = 0;
    double rate = 0;
    auto pause = peer->create_service<Pause>(
      "/rosbag2_player/pause",
      [&](Pause::Request::SharedPtr, Pause::Response::SharedPtr) { ++paused; });
    auto resume = peer->create_service<Resume>(
      "/rosbag2_player/resume",
      [&](Resume::Request::SharedPtr, Resume::Response::SharedPtr) { ++resumed; });
    auto set_rate = peer->create_service<SetRate>(
      "/rosbag2_player/set_rate",
      [&](SetRate::Request::SharedPtr req, SetRate::Response::SharedPtr res) {
        rate = req->rate;
        res->success = true;
      });
    auto panel = panels.createSharedInstance(
      "autoware::visualization::bag_time_manager_rviz_plugin::BagTimeManagerPanel");
    panel->initialize(manager.get());
    paint(*panel);
    auto * pause_button = button(*panel, "Pause");
    auto * apply = button(*panel, "ApplyRate");
    ASSERT_NE(pause_button, nullptr);
    ASSERT_NE(apply, nullptr);
    auto * combo = panel->findChild<QComboBox *>();
    ASSERT_NE(combo, nullptr);
    ASSERT_TRUE(wait(
      [&] { return abstraction->get_raw_node()->count_services("/rosbag2_player/pause") > 0; }));
    pause_button->click();
    ASSERT_TRUE(wait([&] { return paused == 1; }));
    pause_button->click();
    ASSERT_TRUE(wait([&] { return resumed == 1; }));
    combo->setCurrentText("2.0");
    apply->click();
    ASSERT_TRUE(wait([&] { return rate == 2.0; }));
    paint(*panel);
  }

  void active()
  {
    using Message = autoware_internal_planning_msgs::msg::ScoredCandidateTrajectories;
    auto publisher = peer->create_publisher<Message>(
      "/planning/trajectory_selector/ranker/scored_trajectories", 10);
    auto panel = panels.createSharedInstance("rviz_plugins/ActiveGeneratorPanel");
    panel->initialize(manager.get());
    paint(*panel);
    auto * label = panel->findChild<QLabel *>();
    ASSERT_NE(label, nullptr);
    EXPECT_EQ(label->text(), "No data");
    ASSERT_TRUE(wait([&] { return publisher->get_subscription_count() > 0; }));
    Message msg;
    msg.scored_candidate_trajectories.resize(2);
    msg.generator_info.resize(2);
    for (size_t i = 0; i < 2; ++i) {
      msg.scored_candidate_trajectories[i].candidate_trajectory.generator_id.uuid[0] = i + 1;
      msg.scored_candidate_trajectories[i].score = i == 0 ? 0.2 : 0.8;
      msg.generator_info[i].generator_id.uuid[0] = i + 1;
      msg.generator_info[i].generator_name.data = i == 0 ? "rule" : "learned";
    }
    publisher->publish(msg);
    ASSERT_TRUE(wait([&] { return label->text() == "learned"; }));
    paint(*panel);
    msg.scored_candidate_trajectories[0].score = 0.9;
    publisher->publish(msg);
    ASSERT_TRUE(wait([&] { return label->text() == "rule"; }));
    publisher->publish(Message{});
    ASSERT_TRUE(wait([&] { return label->text() == "No data"; }));
  }

  void manual()
  {
    using Service = tier4_external_api_msgs::srv::SetPreferredLane;
    std::vector<uint8_t> directions;
    auto service = peer->create_service<Service>(
      "/planning/mission_planning/manual_lane_change_handler/set_preferred_lane",
      [&](Service::Request::SharedPtr req, Service::Response::SharedPtr res) {
        directions.push_back(req->lane_change_direction);
        res->status.success = true;
      });
    auto panel = panels.createSharedInstance("ManualLaneSelection");
    paint(*panel);
    for (const auto & text :
         {QString::fromUtf8("← Left"), QString(" Auto "), QString::fromUtf8("Right →")}) {
      auto * item = button(*panel, text);
      ASSERT_NE(item, nullptr);
      item->click();
      ASSERT_TRUE(wait([&] {
        return directions.size() == static_cast<size_t>(
                                      text == "← Left"   ? 1
                                      : text == " Auto " ? 2
                                                         : 3);
      }));
    }
    EXPECT_EQ(
      directions, (std::vector<uint8_t>{
                    Service::Request::LEFT, Service::Request::AUTO, Service::Request::RIGHT}));
  }

  void traffic_panel()
  {
    using Message = autoware_perception_msgs::msg::TrafficLightGroupArray;
    using Element = autoware_perception_msgs::msg::TrafficLightElement;
    auto publisher = peer->create_publisher<autoware_map_msgs::msg::LaneletMapBin>(
      "/map/vector_map", rclcpp::QoS(1).transient_local());
    std::vector<Message> output;
    auto subscriber = peer->create_subscription<Message>(
      "/perception/traffic_light_recognition/traffic_signals", 10,
      [&](Message::ConstSharedPtr m) { output.push_back(*m); });
    auto panel = panels.createSharedInstance("rviz_plugins::TrafficLightPublishPanel");
    panel->initialize(manager.get());
    paint(*panel);
    publisher->publish(map());
    auto combos = panel->findChildren<QComboBox *>();
    ASSERT_EQ(combos.size(), 4);
    ASSERT_TRUE(wait([&] { return combos[0]->count() == 1; }));
    EXPECT_EQ(combos[0]->currentText(), "500");
    combos[1]->setCurrentText("GREEN");
    combos[2]->setCurrentText("LEFT_ARROW");
    combos[3]->setCurrentText("FLASHING");
    panel->findChild<QDoubleSpinBox *>()->setValue(0.7);
    auto * set = button(*panel, "SET");
    auto * publish = button(*panel, "PUBLISH");
    auto * reset = button(*panel, "RESET");
    ASSERT_NE(set, nullptr);
    ASSERT_NE(publish, nullptr);
    ASSERT_NE(reset, nullptr);
    set->click();
    publish->click();
    ASSERT_TRUE(wait([&] { return !output.empty(); }));
    ASSERT_EQ(output.back().traffic_light_groups.size(), 1U);
    const auto & group = output.back().traffic_light_groups[0];
    EXPECT_EQ(group.traffic_light_group_id, 500);
    ASSERT_EQ(group.elements.size(), 1U);
    EXPECT_EQ(group.elements[0].color, Element::GREEN);
    EXPECT_EQ(group.elements[0].shape, Element::LEFT_ARROW);
    EXPECT_EQ(group.elements[0].status, Element::FLASHING);
    EXPECT_NEAR(group.elements[0].confidence, 0.7, 1e-5);
    auto * table = panel->findChild<QTableWidget *>();
    ASSERT_NE(table, nullptr);
    EXPECT_EQ(table->rowCount(), 1);
    paint(*panel);
    reset->click();
    ASSERT_TRUE(wait([&] { return table->rowCount() == 0; }));
    const auto count = output.size();
    EXPECT_FALSE(wait([&] { return output.size() > count; }, 250ms));
  }

  void capture(const std::string & name)
  {
    render->getRenderWindow()->render();
    if (const auto * output = std::getenv("TEST_UNDECLARED_OUTPUTS_DIR")) {
      render->getRenderWindow()->captureScreenShot(std::string(output) + "/" + name + ".png");
    }
  }

  static size_t visible_objects(Ogre::SceneNode * node)
  {
    size_t count = 0;
    for (unsigned i = 0; i < node->numAttachedObjects(); ++i) {
      if (node->getAttachedObject(i)->isVisible()) ++count;
    }
    for (unsigned i = 0; i < node->numChildren(); ++i) {
      count += visible_objects(static_cast<Ogre::SceneNode *>(node->getChild(i)));
    }
    return count;
  }

  static bool visible_scene_object(
    Ogre::SceneNode * node, const std::function<bool(const Ogre::MovableObject &)> & matches)
  {
    for (unsigned i = 0; i < node->numAttachedObjects(); ++i) {
      const auto * object = node->getAttachedObject(i);
      if (object->isVisible() && matches(*object)) return true;
    }
    for (unsigned i = 0; i < node->numChildren(); ++i) {
      if (visible_scene_object(static_cast<Ogre::SceneNode *>(node->getChild(i)), matches))
        return true;
    }
    return false;
  }

  void traffic_display()
  {
    manager->getViewManager()->getCurrent()->lookAt(Ogre::Vector3(10, 0, 3));
    auto display =
      displays.createSharedInstance("autoware_traffic_light_rviz_plugin/TrafficLightDisplay");
    display->initialize(manager.get());
    display->setEnabled(true);
    auto publisher = peer->create_publisher<autoware_map_msgs::msg::LaneletMapBin>(
      "/map/vector_map", rclcpp::QoS(1).transient_local());
    auto signal_pub = peer->create_publisher<autoware_perception_msgs::msg::TrafficLightGroupArray>(
      "/perception/traffic_light_recognition/traffic_signals", 10);
    ASSERT_TRUE(wait(
      [&] { return publisher->get_subscription_count() && signal_pub->get_subscription_count(); }));
    const auto map_message = map();
    const auto fixture =
      ::autoware::experimental::lanelet2_utils::from_autoware_map_msgs(map_message);
    ASSERT_EQ(fixture->regulatoryElementLayer.size(), 1U);
    publisher->publish(map_message);
    autoware_perception_msgs::msg::TrafficLightGroupArray message;
    message.traffic_light_groups.resize(1);
    auto & group = message.traffic_light_groups[0];
    group.traffic_light_group_id = 500;
    group.elements.resize(1);
    group.elements[0].color = autoware_perception_msgs::msg::TrafficLightElement::RED;
    group.elements[0].shape = autoware_perception_msgs::msg::TrafficLightElement::CIRCLE;
    auto * root = manager->getSceneManager()->getRootSceneNode();
    auto has_text = [&] {
      return visible_scene_object(root, [](const Ogre::MovableObject & object) {
        const auto * text = dynamic_cast<const rviz_rendering::MovableText *>(&object);
        return text && text->getCaption().find("RED") != std::string::npos;
      });
    };
    auto has_bulb = [&] {
      return visible_scene_object(root, [](const Ogre::MovableObject & object) {
        const auto * entity = dynamic_cast<const Ogre::Entity *>(&object);
        return entity && entity->getParentSceneNode()->_getDerivedPosition().distance(
                           Ogre::Vector3(10, 0, 3)) < 1e-4;
      });
    };
    signal_pub->publish(message);
    ASSERT_TRUE(wait([&] {
      display->update(0.01, 0.01);
      return has_text() && has_bulb();
    }));
    capture("traffic");
    ASSERT_TRUE(wait(
      [&] {
        display->update(0.01, 0.01);
        return !has_text() && !has_bulb();
      },
      2s));
    display->setEnabled(false);
    ASSERT_TRUE(wait([&] { return signal_pub->get_subscription_count() == 0; }));
    display->setEnabled(true);
    ASSERT_TRUE(wait([&] { return signal_pub->get_subscription_count() == 1; }));
  }

  void perception()
  {
    auto display =
      displays.createSharedInstance("tier4_perception_rviz_plugin/DetectedObjectsWithFeature");
    display->initialize(manager.get());
    display->subProp("Topic")->setValue("/test/features");
    display->setEnabled(true);
    using Message = tier4_perception_msgs::msg::DetectedObjectsWithFeature;
    auto publisher = peer->create_publisher<Message>("/test/features", 10);
    ASSERT_TRUE(wait([&] { return publisher->get_subscription_count() == 1; }));
    auto * mode = display->subProp("Color Mode");
    auto * colorbar = display->subProp("Show Colorbar");
    ASSERT_NE(mode, nullptr);
    ASSERT_NE(colorbar, nullptr);
    mode->setValue("Intensity");
    colorbar->setValue(true);
    ASSERT_TRUE(wait([&] {
      for (auto * widget : QApplication::topLevelWidgets()) {
        if (widget != render.get() && widget->isVisible()) {
          EXPECT_FALSE(widget->grab().isNull());
          return true;
        }
      }
      return false;
    }));
    Message msg;
    msg.header.frame_id = "map";
    msg.feature_objects.resize(1);
    auto & cloud = msg.feature_objects[0].feature.cluster;
    cloud.header = msg.header;
    sensor_msgs::PointCloud2Modifier modifier(cloud);
    modifier.setPointCloud2Fields(
      4, "x", 1, sensor_msgs::msg::PointField::FLOAT32, "y", 1,
      sensor_msgs::msg::PointField::FLOAT32, "z", 1, sensor_msgs::msg::PointField::FLOAT32,
      "intensity", 1, sensor_msgs::msg::PointField::UINT8);
    modifier.resize(2);
    sensor_msgs::PointCloud2Iterator<float> x(cloud, "x"), y(cloud, "y"), z(cloud, "z");
    sensor_msgs::PointCloud2Iterator<uint8_t> intensity(cloud, "intensity");
    for (int i = 0; i < 2; ++i, ++x, ++y, ++z, ++intensity) {
      *x = i ? 1.0f : -1.0f;
      *y = i * 0.5f;
      *z = i * 0.5f;
      *intensity = 10 + i * 30;
    }
    const auto baseline = visible_objects(manager->getSceneManager()->getRootSceneNode());
    for (const auto & color : {"Intensity", "Cluster", "Flat"}) {
      display->reset();
      mode->setValue(color);
      publisher->publish(msg);
      ASSERT_TRUE(wait([&] {
        display->update(0.01, 0.01);
        return visible_objects(manager->getSceneManager()->getRootSceneNode()) > baseline;
      }));
      capture(color);
    }
    display->reset();
    display->setEnabled(false);
    ASSERT_TRUE(wait([&] { return publisher->get_subscription_count() == 0; }));
  }

  void camera()
  {
    for (const auto & kind : {QString("BirdEyeView"), QString("ThirdPersonView")}) {
      const auto id = "tier4_camera_view_rviz_plugin/" + kind;
      manager->getViewManager()->setCurrentViewControllerType(id);
      auto * view = manager->getViewManager()->getCurrent();
      ASSERT_NE(view, nullptr);
      EXPECT_EQ(view->getClassId(), id);
      view->lookAt(Ogre::Vector3(3, 2, 0));
      view->reset();
      if (kind == "BirdEyeView") {
        view->subProp("X")->setValue(7.0);
        view->subProp("Y")->setValue(3.0);
      }
      view->update(10ms, 10ms);
      if (kind == "BirdEyeView") {
        const auto position = view->getCamera()->getParentSceneNode()->getPosition();
        EXPECT_FLOAT_EQ(position.x, 7.0);
        EXPECT_FLOAT_EQ(position.y, 3.0);
        EXPECT_FLOAT_EQ(position.z, 500.0);
        EXPECT_EQ(view->getCamera()->getProjectionType(), Ogre::PT_ORTHOGRAPHIC);
      }
      ASSERT_NE(view->getCamera(), nullptr);
      EXPECT_TRUE(std::isfinite(view->getCamera()->getParentSceneNode()->getPosition().x));
      auto tool = tools.createSharedInstance((id + "Tool").toStdString());
      tool->initialize(manager.get());
      tool->activate();
      EXPECT_EQ(manager->getViewManager()->getCurrent()->getClassId(), id);
      tool->deactivate();
    }
    EXPECT_GT(render->width(), 0);
  }
};

TEST_F(Interaction, SelectedPackagePublicContract)
{
  const std::string package = std::getenv("RVIZ_PLUGIN_PACKAGE");
  if (package == "autoware_bag_time_manager_rviz_plugin")
    bag();
  else if (package == "tier4_active_generator_rviz_plugin")
    active();
  else if (package == "tier4_manual_lane_change_rviz_plugin")
    manual();
  else if (package == "tier4_traffic_light_rviz_plugin")
    traffic_panel();
  else if (package == "autoware_traffic_light_rviz_plugin")
    traffic_display();
  else if (package == "tier4_perception_rviz_plugin")
    perception();
  else if (package == "tier4_camera_view_rviz_plugin")
    camera();
  else
    FAIL() << "Unknown plugin package " << package;
  render->getRenderWindow()->render();
  if (const auto * output = std::getenv("TEST_UNDECLARED_OUTPUTS_DIR")) {
    render->getRenderWindow()->captureScreenShot(std::string(output) + "/render.png");
  }
}
}  // namespace

int main(int argc, char ** argv)
{
  QApplication app(argc, argv);
  rclcpp::init(argc, argv);
  testing::InitGoogleTest(&argc, argv);
  const auto result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
