# The ROS 2 Iron nodes of the slow tests: RoboStack serves no Iron channel, so they run in a container.
FROM ros:iron-ros-base
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ros-iron-demo-nodes-cpp ros-iron-rmw-cyclonedds-cpp ros-iron-action-tutorials-cpp \
    && rm -rf /var/lib/apt/lists/*
