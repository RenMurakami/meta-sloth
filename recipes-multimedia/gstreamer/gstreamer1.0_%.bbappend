# Tracer hooks: the points in GStreamer core where tracers (GstShark,
# recipes-multimedia/gst-shark) receive their events.  oe-core builds the
# core without them, and then every tracer loads but measures nothing.
# With no tracer named in GST_TRACERS, a hook costs one check per event.
PACKAGECONFIG:append = " tracer-hooks"
