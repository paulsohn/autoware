    // Keep the CPU Buffer implementation. Assigning the entire Cloud would
    // clone the incoming view and discard the preallocated destination.
    local->header = c->header;
    local->height = c->height;
    local->width = c->width;
    local->fields = c->fields;
    local->is_bigendian = c->is_bigendian;
    local->point_step = c->point_step;
    local->row_step = c->row_step;
    local->is_dense = c->is_dense;
    local->data = dynamic_cast<const rmw_agnocast::HostCloudView &>(*c->data.get_impl()).bytes();
