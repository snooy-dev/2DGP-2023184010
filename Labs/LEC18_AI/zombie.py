import random
import math

from pico2d import load_image, load_font, draw_rectangle, get_canvas_width, get_canvas_height
import py_trees

import common
import game_framework

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
CHASE_RANGE = 7.0 * PIXEL_PER_METER
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

ANIMATION_NAMES = ['Walk', 'Idle']
PATROL_POINTS = (
    (43, 274), (1118, 274), (1050, 494), (575, 804),
    (235, 991), (575, 804), (1050, 494), (1118, 274),
)


class IsBoyNearby(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__('IsBoyNearby')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None:
            return py_trees.common.Status.FAILURE
        distance = math.hypot(boy.x - self.zombie.x, boy.y - self.zombie.y)
        if distance <= CHASE_RANGE:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class SetPatrolLocation(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__('SetPatrolLocation')
        self.zombie = zombie
        self.blackboard = self.attach_blackboard_client(namespace='zombie')
        self.blackboard.register_key(key='target', access=py_trees.common.Access.WRITE)

    def update(self):
        self.blackboard.target = PATROL_POINTS[self.zombie.patrol_index]
        return py_trees.common.Status.SUCCESS


class MoveToTarget(py_trees.behaviour.Behaviour):
    def __init__(self, zombie, name='MoveToTarget'):
        super().__init__(name)
        self.zombie = zombie
        self.blackboard = self.attach_blackboard_client(namespace='zombie')
        self.blackboard.register_key(key='target', access=py_trees.common.Access.READ)

    def update(self):
        zombie = self.zombie
        tx, ty = self.blackboard.target
        dx, dy = tx - zombie.x, ty - zombie.y
        distance = math.hypot(dx, dy)
        step = RUN_SPEED_PPS * game_framework.frame_time

        if distance > 0:
            zombie.dir = math.atan2(dy, dx)
        if distance <= step:
            zombie.x, zombie.y = tx, ty
            zombie.speed = 0.0
            zombie.state = 'Idle'
            return py_trees.common.Status.SUCCESS

        zombie.x += dx / distance * step
        zombie.y += dy / distance * step
        zombie.speed = RUN_SPEED_PPS
        zombie.state = 'Walk'
        return py_trees.common.Status.RUNNING


class MoveToPatrolLocation(MoveToTarget):
    def __init__(self, zombie):
        super().__init__(zombie, name='MoveToPatrolLocation')

    def update(self):
        status = super().update()
        if status == py_trees.common.Status.SUCCESS:
            self.zombie.patrol_index = (self.zombie.patrol_index + 1) % len(PATROL_POINTS)
        return status


class MoveToBoy(MoveToTarget):
    def __init__(self, zombie):
        super().__init__(zombie, name='MoveToBoy')
        self.blackboard.register_key(key='target', access=py_trees.common.Access.WRITE)

    def update(self):
        self.blackboard.target = (common.boy.x, common.boy.y)
        return super().update()


class Zombie:
    images = None
    font = None
    marker_image = None

    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                name: [load_image(f'./zombie/{name} ({i}).png') for i in range(1, 11)]
                for name in ANIMATION_NAMES
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.marker_image = load_image('hand_arrow.png')

    def __init__(self, x=None, y=None):
        self.load_images()
        self.x = x if x is not None else random.randint(100, get_canvas_width() - 100)
        self.y = y if y is not None else random.randint(100, get_canvas_height() - 100)
        self.dir = 0.0  # 이동 방향 (라디안)
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0  # 주운 공의 개수
        self.patrol_index = 0

        move_to_patrol_location = MoveToPatrolLocation(self)
        self.blackboard = move_to_patrol_location.blackboard
        chase = py_trees.composites.Sequence(
            name='Chase', memory=False, children=[IsBoyNearby(self), MoveToBoy(self)]
        )
        patrol = py_trees.composites.Sequence(
            name='Patrol', memory=True, children=[SetPatrolLocation(self), move_to_patrol_location]
        )
        root = py_trees.composites.Selector(
            name='Chase or Patrol', memory=False, children=[chase, patrol]
        )
        self.behavior_tree = py_trees.trees.BehaviourTree(root)

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        self.behavior_tree.tick()

    def draw(self):
        image = Zombie.images[self.state][int(self.frame)]
        if math.cos(self.dir) < 0:  # 왼쪽을 향하고 있으면 좌우 반전
            image.composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            image.draw(self.x, self.y, 100, 100)
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        if self.blackboard.exists('target'):
            tx, ty = self.blackboard.target
            Zombie.marker_image.draw(tx + 25, ty - 25)  # 화살표 끝을 목표 위치에 맞춘다.
        draw_rectangle(*self.get_bb())

    # 바운딩 박스: (left, bottom, right, top)
    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1
