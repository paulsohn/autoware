#include "endpoints.hpp"

#include <agnocast/agnocast_subscription.hpp>

#include <sys/eventfd.h>
#include <unistd.h>

#include <system_error>
#include <thread>

namespace rmw_agnocast::endpoints
{
std::string node_name(const rmw_node_t & owner)
{
  std::string name = owner.namespace_;
  if (name.empty() || name.back() != '/') name += '/';
  return name + owner.name;
}

struct TransportReader::Registrations
{
  std::vector<std::unique_ptr<agnocast::IpcSubscription>> routes;
};

// A retained sample needs the subscriptions, but must never keep a worker alive.
struct TransportReader::Worker
{
  std::mutex acquire_mutex;
  int stop_fd = -1;
  std::thread thread;
};

TransportReader::TransportReader(Reader & reader)
: reader_(reader), registrations_(std::make_shared<Registrations>()), worker_(std::make_unique<Worker>())
{
}

TransportReader::~TransportReader() = default;

void TransportReader::attach(const std::string & route, bool ignore_local)
{
  registrations_->routes.push_back(std::make_unique<agnocast::IpcSubscription>(
    node_name(*reader_.owner_node), route, reader_.transport_qos(true), ignore_local));
}

void TransportReader::start()
{
  worker_->stop_fd = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK);
  if (worker_->stop_fd < 0)
    throw std::system_error(errno, std::generic_category(), "create IPC stop descriptor");
  try {
    worker_->thread = std::thread(&TransportReader::run, this);
  } catch (...) {
    close(worker_->stop_fd);
    throw;
  }
}

void TransportReader::run() try {
  std::vector<pollfd> descriptors;
  append_routes(descriptors);
  descriptors.push_back({worker_->stop_fd, POLLIN, 0});
  for (;;) {
    if (poll(descriptors.data(), descriptors.size(), -1) < 0) {
      if (errno == EINTR) continue;
      throw std::system_error(errno, std::generic_category(), "poll IPC routes");
    }
    // Check shutdown first, even when a busy route is continuously readable.
    if (descriptors.back().revents) return;
    acquire_ready(descriptors.data(), descriptors.size() - 1);
  }
} catch (...) {
  reader_.fail(std::current_exception());
}

void TransportReader::stop()
{
  if (!worker_->thread.joinable()) return;
  while (eventfd_write(worker_->stop_fd, 1) < 0 && errno == EINTR) {
  }
  worker_->thread.join();
  close(worker_->stop_fd);
}

std::shared_ptr<TransportReader::ViewOwner> TransportReader::retain(const Loan & sample) const
{
  return std::make_shared<ViewOwner>(ViewOwner{registrations_, sample});
}

size_t TransportReader::publisher_count() const
{
  size_t count = 0;
  for (const auto & route : registrations_->routes) count += route->get_publisher_count();
  return count;
}

void TransportReader::append_routes(std::vector<pollfd> & descriptors) const
{
  for (const auto & route : registrations_->routes) descriptors.push_back({route->fd(), POLLIN, 0});
}

bool TransportReader::drain(const pollfd * descriptors, bool opportunistic)
{
  // Several wait sets can signal the same reader. Keep receive and admission in order.
  std::unique_lock lock(worker_->acquire_mutex, std::defer_lock);
  // A new registration must not install a callback between checking
  // eligibility and admission. Never wait for it on an executor thread.
  std::unique_lock registration(reader_.callback_mutex, std::defer_lock);
  if (opportunistic) {
    if (!lock.try_lock() || !registration.try_lock() || reader_.worker_only) return false;
  } else {
    lock.lock();
  }
  const auto & routes = registrations_->routes;
  for (size_t i = 0; i < routes.size(); ++i) {
    if (!descriptors || (descriptors[i].revents & POLLIN))
      routes[i]->receive([this](Loan sample) { reader_.admit(std::move(sample)); });
  }
  return true;
}

void TransportReader::acquire()
{
  drain(nullptr);
}

bool TransportReader::acquire_ready(const pollfd * descriptors, size_t count, bool opportunistic)
{
  if (count != registrations_->routes.size()) throw std::logic_error("IPC route count mismatch");
  for (size_t i = 0; i < count; ++i) {
    if (descriptors[i].revents & (POLLERR | POLLHUP | POLLNVAL))
      throw std::runtime_error("invalid IPC route descriptor");
  }
  return drain(descriptors, opportunistic);
}

}  // namespace rmw_agnocast::endpoints
