from pico2d import get_canvas_height, load_font, load_image
from py_trees.blackboard import Blackboard


class BlackboardDisplay:
    def __init__(self, namespace):
        self.namespace = namespace + '/'
        self.image = load_image('blackboard.png')
        self.font = load_font('ENCR10B.TTF', 20)

    def update(self):
        pass

    def draw(self):
        left, top = 12, get_canvas_height() - 12
        self.image.draw(left + self.image.w // 2, top - self.image.h // 2)

        x, y = left + 24, top - 32
        chalk = (244, 245, 228)
        self.font.draw(x, y, 'Zombie Blackboard', chalk)
        y -= 30
        for key in sorted(Blackboard.keys()):
            if key.startswith(self.namespace) and Blackboard.exists(key):
                name = key.removeprefix(self.namespace)
                value = Blackboard.get(key)
                if isinstance(value, tuple) and all(isinstance(item, (int, float)) for item in value):
                    value = tuple(round(item, 1) for item in value)
                self.font.draw(x, y, f'{name}: {value}', chalk)
                y -= 24
