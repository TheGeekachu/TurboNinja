import os
import sys
import math
import random
import pygame
import asyncio
from scripts.utils import load_image, load_images, Animation
from scripts.entities import PhysicsEntity, Player, Enemy
from scripts.tilemap import Tilemap
from scripts.clouds import Clouds
from scripts.particle import Particle
from scripts.spark import Spark

CREDITS = 'a game by TheGeekachu'
RED = (226, 64, 56)
GOLD = (255, 214, 92)
WHITE = (245, 245, 250)
INK = (20, 22, 40)
NAVY = (40, 46, 84)

class Game:
    def __init__(self):
        pygame.init()

        pygame.display.set_caption('TurboNinja')
        self.screen = pygame.display.set_mode((640, 480))
        self.display = pygame.Surface((320, 240), pygame.SRCALPHA)
        self.display_2 = pygame.Surface((320, 240))

        self.clock = pygame.time.Clock()
        
        self.movement = [False, False]
        
        self.assets = {
            'decor': load_images('tiles/decor'),
            'grass': load_images('tiles/grass'),
            'large_decor': load_images('tiles/large_decor'),
            'stone': load_images('tiles/stone'),
            'player': load_image('entities/player.png'),
            'background': load_image('background.png'),
            'clouds': load_images('clouds'),
            'enemy/idle': Animation(load_images('entities/enemy/idle'), img_dur=6),
            'enemy/run': Animation(load_images('entities/enemy/run'), img_dur=4),
            'player/idle': Animation(load_images('entities/player/idle'), img_dur=6),
            'player/run': Animation(load_images('entities/player/run'), img_dur=4),
            'player/jump': Animation(load_images('entities/player/jump')),
            'player/slide': Animation(load_images('entities/player/slide')),
            'player/wall_slide': Animation(load_images('entities/player/wall_slide')),
            'particle/leaf': Animation(load_images('particles/leaf'), img_dur=20, loop=False),
            'particle/particle': Animation(load_images('particles/particle'), img_dur=6, loop=False),
            'gun': load_image('gun.png'),
            'projectile': load_image('projectile.png'),
        }

        self.sfx = {
            'jump': pygame.mixer.Sound('data/sfx/jump.wav'),
            'dash': pygame.mixer.Sound('data/sfx/jump.wav'),
            'hit': pygame.mixer.Sound('data/sfx/jump.wav'),
            'shoot': pygame.mixer.Sound('data/sfx/jump.wav'),
            'ambience': pygame.mixer.Sound('data/sfx/jump.wav'),
        }
        
        self.sfx['ambience'].set_volume(0)
        self.sfx['shoot'].set_volume(0)
        self.sfx['hit'].set_volume(0)
        self.sfx['dash'].set_volume(0)
        self.sfx['jump'].set_volume(0)

        self.clouds = Clouds(self.assets['clouds'], count=16)
        self.player = Player(self, (50, 50), (8, 15))
        self.tilemap = Tilemap(self, tile_size=16)
        
        try:
            self.max_levels = len([f for f in os.listdir('data/maps') if f.endswith('.json')])
        except Exception:
            self.max_levels = 25
        
        self.level = 0
        self.load_level(self.level)
        self.screenshake = 0

        self.state = 'menu'
        self.menu_t = 0
        self.fade = 255
        self.button_rect = pygame.Rect(0, 0, 0, 0)
        self.deco_particles = []
        self.font_title = pygame.font.Font(None, 46)
        self.font_mid = pygame.font.Font(None, 26)
        self.font_small = pygame.font.Font(None, 15)
        self.menu_player = self.assets['player/idle'].copy()
        self.menu_enemy = self.assets['enemy/idle'].copy()
        self.menu_jump = self.assets['player/jump'].copy()
        
    def load_level(self, map_id):
        self.tilemap.load('data/maps/' + str(map_id) + '.json')
        
        self.leaf_spawners = []
        for tree in self.tilemap.extract([('large_decor', 2)], keep=True):
            self.leaf_spawners.append(pygame.Rect(4 + tree['pos'][0], 4 + tree['pos'][1], 23, 13))
            
        self.enemies = []
        for spawner in self.tilemap.extract([('spawners', 0), ('spawners', 1)]):
            if spawner['variant'] == 0:
                self.player.pos = spawner['pos']
                self.player.air_time = 0
            else:
                self.enemies.append(Enemy(self, spawner['pos'], (8, 15)))
            
        self.projectiles = []
        self.particles = []
        self.sparks = []
        
        self.scroll = [0, 0]
        self.dead = 0
        self.transition = -30

    def mouse_pos(self):
        mx, my = pygame.mouse.get_pos()
        return (mx * self.display_2.get_width() / self.screen.get_width(),
                my * self.display_2.get_height() / self.screen.get_height())

    def draw_text(self, surf, s, font, color, center, outline=INK, shadow=True):
        img = font.render(s, False, color)
        ol = font.render(s, False, outline)
        r = img.get_rect(center=center)
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            surf.blit(ol, (r.x + ox, r.y + oy))
        if shadow:
            surf.blit(ol, (r.x, r.y + 2))
        surf.blit(img, r)
        return r

    def draw_button(self, surf, label, center, size=(112, 30)):
        rect = pygame.Rect(0, 0, size[0], size[1])
        rect.center = center
        mx, my = self.mouse_pos()
        hover = rect.collidepoint(mx, my)
        pressed = hover and pygame.mouse.get_pressed()[0]
        body = rect.move(0, 2 if pressed else 0)
        pygame.draw.rect(surf, INK, body.move(0, 3), border_radius=6)
        pygame.draw.rect(surf, RED if hover else NAVY, body, border_radius=6)
        pygame.draw.rect(surf, GOLD if hover else WHITE, body, 2, border_radius=6)
        self.draw_text(surf, label, self.font_mid, WHITE, (body.centerx, body.centery), shadow=False)
        if hover:
            pulse = int(2 * math.sin(self.menu_t * 0.2))
            cy = body.centery
            pygame.draw.polygon(surf, GOLD, [(body.left - 12 + pulse, cy - 5), (body.left - 12 + pulse, cy + 5), (body.left - 4 + pulse, cy)])
            pygame.draw.polygon(surf, GOLD, [(body.right + 12 - pulse, cy - 5), (body.right + 12 - pulse, cy + 5), (body.right + 4 - pulse, cy)])
        return rect

    def draw_ground_scene(self, surf):
        g = self.assets['grass']
        for x in range(0, 320, 16):
            surf.blit(g[1], (x, 196))
            surf.blit(g[8], (x, 212))
            surf.blit(g[8], (x, 228))
        for x, v in ((40, 0), (72, 2), (120, 1), (200, 3), (248, 2), (296, 0)):
            surf.blit(self.assets['decor'][v], (x, 180))
        surf.blit(self.assets['large_decor'][2], (4, 196 - 43))
        surf.blit(self.assets['large_decor'][2], (280, 196 - 43))
        surf.blit(self.assets['large_decor'][0], (150, 196 - 9))
        surf.blit(self.assets['large_decor'][1], (186, 196 - 10))

    def leaves(self, surf):
        if random.random() < 0.08:
            pos = (random.random() * 320, -10)
            self.deco_particles.append(Particle(self, 'leaf', pos, velocity=[-0.1, 0.3], frame=random.randint(0, 20)))
        for particle in self.deco_particles.copy():
            kill = particle.update()
            particle.render(surf, offset=(0, 0))
            particle.pos[0] += math.sin(particle.animation.frame * 0.035) * 0.3
            if kill:
                self.deco_particles.remove(particle)

    def apply_fade(self, surf):
        if self.fade > 0:
            self.fade = max(0, self.fade - 6)
            ov = pygame.Surface(surf.get_size())
            ov.set_alpha(self.fade)
            surf.blit(ov, (0, 0))

    def present(self, shake=(0, 0)):
        self.screen.blit(pygame.transform.scale(self.display_2, self.screen.get_size()), shake)
        pygame.display.update()

    def start_game(self):
        self.level = 0
        self.movement = [False, False]
        self.load_level(self.level)
        self.state = 'play'
        pygame.mouse.set_visible(False)

    def go_menu(self):
        self.state = 'menu'
        self.menu_t = 0
        self.fade = 255
        pygame.mouse.set_visible(True)

    def menu_frame(self):
        self.menu_t += 1
        s = self.display_2
        s.blit(self.assets['background'], (0, 0))
        self.clouds.update()
        self.clouds.render(s, offset=(int(self.menu_t * 0.4), 0))
        self.draw_ground_scene(s)

        self.menu_player.update()
        s.blit(self.menu_player.img(), (88 - 3, 181 - 3))
        self.menu_enemy.update()
        s.blit(pygame.transform.flip(self.menu_enemy.img(), True, False), (228 - 3, 181 - 3))
        gun = self.assets['gun']
        s.blit(pygame.transform.flip(gun, True, False), (228 - gun.get_width(), 181 + 7))

        self.leaves(s)

        bob = math.sin(self.menu_t * 0.05) * 3
        w1 = self.font_title.size('TURBO')[0]
        w2 = self.font_title.size('NINJA')[0]
        left = 160 - (w1 + w2) / 2
        self.draw_text(s, 'TURBO', self.font_title, RED, (left + w1 / 2, 62 + bob))
        self.draw_text(s, 'NINJA', self.font_title, WHITE, (left + w1 + w2 / 2, 62 + bob))
        self.draw_text(s, 'DASH THROUGH THEM ALL', self.font_small, GOLD, (160, 96), shadow=False)

        self.button_rect = self.draw_button(s, 'PLAY', (160, 136))

        self.draw_text(s, 'ARROWS: MOVE / JUMP     X: DASH', self.font_small, WHITE, (160, 224), shadow=False)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_game()
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.button_rect.collidepoint(self.mouse_pos()):
                    self.start_game()
                    return

        self.apply_fade(s)
        self.present()

    def end_frame(self):
        self.menu_t += 1
        s = self.display_2
        s.blit(self.assets['background'], (0, 0))
        self.clouds.update()
        self.clouds.render(s, offset=(int(self.menu_t * 0.4), 0))
        self.draw_ground_scene(s)

        hop = abs(math.sin(self.menu_t * 0.07)) * 16
        if hop > 1:
            self.menu_jump.update()
            img = self.menu_jump.img()
        else:
            self.menu_player.update()
            img = self.menu_player.img()
        s.blit(img, (156 - 3, 181 - 3 - hop))

        self.leaves(s)

        bob = math.sin(self.menu_t * 0.05) * 2
        self.draw_text(s, 'End of', self.font_title, GOLD, (160, 40 + bob))
        self.draw_text(s, 'TURBONINJA!', self.font_title, WHITE, (160, 74 + bob))
        self.draw_text(s, "YOU'VE CLEARED ALL %d LEVELS!" % self.max_levels, self.font_small, WHITE, (160, 102), shadow=False)
        self.draw_text(s, CREDITS, self.font_small, GOLD, (160, 116), shadow=False)

        self.button_rect = self.draw_button(s, 'MAIN MENU', (160, 146), size=(130, 30))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.go_menu()
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.button_rect.collidepoint(self.mouse_pos()):
                    self.go_menu()
                    return

        self.apply_fade(s)
        self.present()

    def play_frame(self):
        self.display.fill((0, 0, 0, 0))
        self.display_2.blit(self.assets['background'], (0, 0))
        self.screenshake = max(0, self.screenshake - 1)
        
        if not len(self.enemies):
            self.transition += 1
            if self.transition > 30:
                if self.level >= self.max_levels - 1:
                    self.state = 'end'
                    self.menu_t = 0
                    self.fade = 255
                    self.deco_particles = []
                    pygame.mouse.set_visible(True)
                    return
                self.level = min(self.level + 1, self.max_levels - 1)
                self.load_level(self.level)
        if self.transition < 0:
            self.transition += 1
        
        if self.dead:
            self.dead += 1
            if self.dead >= 10:
                self.transition = min(30, self.transition + 1)
            if self.dead > 40:
                self.load_level(self.level)
        
        self.scroll[0] += (self.player.rect().centerx - self.display.get_width() / 2 - self.scroll[0]) / 30
        self.scroll[1] += (self.player.rect().centery - self.display.get_height() / 2 - self.scroll[1]) / 30
        render_scroll = (int(self.scroll[0]), int(self.scroll[1]))
        
        for rect in self.leaf_spawners:
            if random.random() * 49999 < rect.width * rect.height:
                pos = (rect.x + random.random() * rect.width, rect.y + random.random() * rect.height)
                self.particles.append(Particle(self, 'leaf', pos, velocity=[-0.1, 0.3], frame=random.randint(0, 20)))
        
        self.clouds.update()
        # Note to self: to add outlines to the clouds, set this to self.display in clouds.render()
        self.clouds.render(self.display_2, offset=render_scroll)
        
        self.tilemap.render(self.display, offset=render_scroll)
        
        for enemy in self.enemies.copy():
            kill = enemy.update(self.tilemap, (0, 0))
            enemy.render(self.display, offset=render_scroll)
            if kill:
                self.enemies.remove(enemy)
        
        if not self.dead:
            self.player.update(self.tilemap, (self.movement[1] - self.movement[0], 0))
            self.player.render(self.display, offset=render_scroll)
        
        # [[x, y], direction, timer]
        for projectile in self.projectiles.copy():
            projectile[0][0] += projectile[1]
            projectile[2] += 1
            img = self.assets['projectile']
            self.display.blit(img, (projectile[0][0] - img.get_width() / 2 - render_scroll[0], projectile[0][1] - img.get_height() / 2 - render_scroll[1]))
            if self.tilemap.solid_check(projectile[0]):
                self.projectiles.remove(projectile)
                for i in range(4):
                    self.sparks.append(Spark(projectile[0], random.random() - 0.5 + (math.pi if projectile[1] > 0 else 0), 2 + random.random()))
            elif projectile[2] > 360:
                self.projectiles.remove(projectile)
            elif abs(self.player.dashing) < 50:
                if self.player.rect().collidepoint(projectile[0]):
                    self.projectiles.remove(projectile)
                    self.dead += 1
                    self.sfx['hit'].play()
                    self.screenshake = max(16, self.screenshake)
                    for i in range(30):
                        angle = random.random() * math.pi * 2
                        speed = random.random() * 5
                        self.sparks.append(Spark(self.player.rect().center, angle, 2 + random.random()))
                        self.particles.append(Particle(self, 'particle', self.player.rect().center, velocity=[math.cos(angle + math.pi) * speed * 0.5, math.sin(angle + math.pi) * speed * 0.5], frame=random.randint(0, 7)))
                    
        for spark in self.sparks.copy():
            kill = spark.update()
            spark.render(self.display, offset=render_scroll)
            if kill:
                self.sparks.remove(spark)

        display_mask = pygame.mask.from_surface(self.display)
        display_silhouette = display_mask.to_surface(setcolor=(0, 0, 0, 180), unsetcolor=(0, 0, 0, 0))
        for offset in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            self.display_2.blit(display_silhouette, offset)

        for particle in self.particles.copy():
            kill = particle.update()
            particle.render(self.display, offset=render_scroll)
            if particle.type == 'leaf':
                particle.pos[0] += math.sin(particle.animation.frame * 0.035) * 0.3
            if kill:
                self.particles.remove(particle)
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_LEFT:
                    self.movement[0] = True
                if event.key == pygame.K_RIGHT:
                    self.movement[1] = True
                if event.key == pygame.K_UP:
                    if self.player.jump():
                        self.sfx['jump'].play()
                if event.key == pygame.K_x:
                    self.player.dash()
            if event.type == pygame.KEYUP:
                if event.key == pygame.K_LEFT:
                    self.movement[0] = False
                if event.key == pygame.K_RIGHT:
                    self.movement[1] = False
        
        if self.transition:
            transition_surf = pygame.Surface(self.display.get_size())
            pygame.draw.circle(transition_surf, (255, 255, 255), (self.display.get_width() // 2, self.display.get_height() // 2), (30 - abs(self.transition)) * 8)
            transition_surf.set_colorkey((255, 255, 255))
            self.display.blit(transition_surf, (0, 0))

        self.display_2.blit(self.display, (0, 0))

        screenshake_offset = (random.random() * self.screenshake - self.screenshake / 2, random.random() * self.screenshake - self.screenshake / 2)
        self.present(screenshake_offset)

    async def run(self):
        while True:
            if self.state == 'menu':
                self.menu_frame()
            elif self.state == 'end':
                self.end_frame()
            else:
                self.play_frame()

            self.clock.tick(60)

            await asyncio.sleep(0)

if __name__ == '__main__':
    asyncio.run(Game().run())