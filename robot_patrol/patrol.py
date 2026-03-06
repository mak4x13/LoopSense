import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry     # <-- Real robot position!
from sensor_msgs.msg import LaserScan
import math

class Patrol(Node):

    def __init__(self):
        super().__init__('patrol_node')

        # Subscriptions
        self.scan_sub = self.create_subscription(LaserScan, 'scan', self.sensor_callback, 10)
        self.odom_sub = self.create_subscription(Odometry, 'odom', self.odom_callback, 10)

        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', 5)
        self.control_timer = self.create_timer(0.1, self.command_publisher)

        # Movement data
        self.cmd = Twist()
        self.left_side = 0.0
        self.front = 0.0
        self.right_side = 0.0
        self.back_side = 0.0

        self.min_distance = 0.35
        self.side_threshold = 0.15

        # Revolution logic
        self.start_position = None
        self.current_position = None
        self.revolutions_count = 0
        self.has_left_start = False
        self.rev_threshold = 0.3  # meters

    def sensor_callback(self, msg: LaserScan):
        self.right_side = msg.ranges[230]
        self.front = msg.ranges[360]
        self.left_side = msg.ranges[400]
        self.back_side = msg.ranges[0]

    def odom_callback(self, msg: Odometry):
        # Record current position from odometry
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        self.current_position = (x, y)
        # Record start position only once
        if self.start_position is None:
            self.start_position = (x, y)

    def command_publisher(self):
        linear_vel = 0.15

        if self.left_side < self.side_threshold and self.front > self.min_distance:
            self.cmd.linear.x = linear_vel * 0.5
            self.cmd.angular.z = -0.15
        elif self.right_side < self.side_threshold and self.front > self.min_distance:
            self.cmd.linear.x = linear_vel * 0.5
            self.cmd.angular.z = 0.15
        elif self.front > self.min_distance:
            self.cmd.linear.x = linear_vel
            self.cmd.angular.z = 0.0
        elif self.front < self.min_distance:
            if self.compare_sides(self.left_side, self.right_side):
                self.cmd.linear.x = linear_vel * 0.25
                self.cmd.angular.z = 0.35
            else:
                self.cmd.linear.x = linear_vel * 0.25
                self.cmd.angular.z = -0.35

        if self.back_side < self.side_threshold:
            self.cmd.linear.x = 0.0
            self.cmd.angular.z = 0.25

        self.cmd_pub.publish(self.cmd)
        self.track_revolutions()

    def compare_sides(self, left, right):
        return left >= right

    def track_revolutions(self):
        # Only run when both positions available
        if self.start_position is None or self.current_position is None:
            return

        distance_from_start = self.calculate_distance(self.start_position, self.current_position)

        # Wait until robot has left the starting area
        if not self.has_left_start:
            if distance_from_start > self.rev_threshold:
                self.has_left_start = True
            return

        # When robot returns close to start, count revolution and wait for next departure
        if self.has_left_start and distance_from_start < self.rev_threshold:
            self.revolutions_count += 1
            self.get_logger().info(f"Completed revolution #{self.revolutions_count}")
            self.has_left_start = False  # Wait for it to leave again

    def calculate_distance(self, pos1, pos2):
        return math.sqrt((pos2[0] - pos1[0])**2 + (pos2[1] - pos1[1])**2)

def main(args=None):
    rclpy.init(args=args)
    patrol_node = Patrol()
    try:
        rclpy.spin(patrol_node)
    except KeyboardInterrupt:
        pass
    finally:
        patrol_node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
