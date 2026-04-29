import tkinter as tk
from tkinter import messagebox
import random


GRID_SIZE = 10
SHIPS_CONFIG = [
    ("Porte-avions", 5),
    ("Cuirassé", 4),
    ("Croiseur", 3),
    ("Sous-marin", 3),
    ("Torpilleur", 2),
]

# États logiques d'une case
EMPTY = 0
HIT = 2
MISS = 3


class Ship:
    """Représente un navire individuel avec ses positions et son état."""

    def __init__(self, name, size, positions):
        self.name = name
        self.size = size
        self.positions = set(positions)  # ensemble de tuples (x, y)
        self.hits = set()

    def register_hit(self, pos):
        if pos in self.positions:
            self.hits.add(pos)
            return True
        return False

    def is_sunk(self):
        return self.hits == self.positions


class Board:
    """Plateau logique : grille + liste de navires."""

    def __init__(self):
        self.grid = [[EMPTY] * GRID_SIZE for _ in range(GRID_SIZE)]
        self.ships = []

    def place_ships_randomly(self):
        for name, size in SHIPS_CONFIG:
            placed = False
            attempts = 0
            while not placed and attempts < 1000:
                attempts += 1
                orientation = random.choice(["H", "V"])
                if orientation == "H":
                    x = random.randint(0, GRID_SIZE - 1)
                    y = random.randint(0, GRID_SIZE - size)
                    positions = [(x, y + i) for i in range(size)]
                else:
                    x = random.randint(0, GRID_SIZE - size)
                    y = random.randint(0, GRID_SIZE - 1)
                    positions = [(x + i, y) for i in range(size)]

                if self._can_place(positions):
                    ship = Ship(name, size, positions)
                    self.ships.append(ship)
                    placed = True

    def _can_place(self, positions):
        """Vérifie qu'aucune case n'est occupée et qu'aucune n'est adjacente
        à un navire existant (règle classique : navires non collés)."""
        occupied = set()
        for ship in self.ships:
            occupied.update(ship.positions)

        for (x, y) in positions:
            # Case + voisinage (8 directions)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if (nx, ny) in occupied:
                        return False
        return True

    def receive_shot(self, x, y):
        """Retourne ('hit', ship) | ('miss', None) | ('already', None)."""
        if self.grid[x][y] in (HIT, MISS):
            return ("already", None)

        for ship in self.ships:
            if (x, y) in ship.positions:
                ship.register_hit((x, y))
                self.grid[x][y] = HIT
                return ("hit", ship)

        self.grid[x][y] = MISS
        return ("miss", None)

    def all_sunk(self):
        return all(ship.is_sunk() for ship in self.ships)

    def has_ship_at(self, x, y):
        for ship in self.ships:
            if (x, y) in ship.positions:
                return ship
        return None


class SmartAI:
    """IA qui passe en mode 'chasse' après un coup au but."""

    def __init__(self):
        self.untried = [(i, j) for i in range(GRID_SIZE) for j in range(GRID_SIZE)]
        random.shuffle(self.untried)
        self.targets_queue = []  # cases adjacentes à essayer après un hit
        self.last_hits = []  # hits successifs sur le même navire

    def next_shot(self):
        # Mode chasse : on a une queue de cibles prioritaires
        while self.targets_queue:
            shot = self.targets_queue.pop(0)
            if shot in self.untried:
                self.untried.remove(shot)
                return shot

        # Mode recherche : on tire dans l'untried
        if self.untried:
            return self.untried.pop()
        return None

    def report_result(self, shot, result, ship_sunk):
        x, y = shot

        if result == "hit":
            self.last_hits.append(shot)

            if ship_sunk:
                # Navire coulé : on nettoie et on repart en recherche
                self.targets_queue.clear()
                self.last_hits.clear()
                return

            if len(self.last_hits) >= 2:
                # On connaît l'orientation : on continue dans la même direction
                (x1, y1), (x2, y2) = self.last_hits[-2], self.last_hits[-1]
                if x1 == x2:  # horizontal
                    candidates = [(x1, min(y1, y2) - 1), (x1, max(y1, y2) + 1)]
                else:  # vertical
                    candidates = [(min(x1, x2) - 1, y1), (max(x1, x2) + 1, y1)]
                # On priorise ces candidats au début de la queue
                for c in candidates:
                    if self._in_grid(c) and c in self.untried and c not in self.targets_queue:
                        self.targets_queue.insert(0, c)
            else:
                # Premier hit : on ajoute les 4 voisins
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = x + dx, y + dy
                    if self._in_grid((nx, ny)) and (nx, ny) in self.untried:
                        self.targets_queue.append((nx, ny))

        elif result == "miss" and self.last_hits:
            # On garde la file de cibles pour continuer à chasser le navire
            pass

    def _in_grid(self, pos):
        x, y = pos
        return 0 <= x < GRID_SIZE and 0 <= y < GRID_SIZE


class BattleshipGame:
    def __init__(self, root):
        self.root = root
        self.root.title("Bataille Navale")
        self.root.configure(bg="#f0f0f0")
        self.root.resizable(False, False)

        self._init_game_state()
        self._build_ui()
        self._refresh_display()

    def _init_game_state(self):
        self.player_board = Board()
        self.enemy_board = Board()
        self.player_board.place_ships_randomly()
        self.enemy_board.place_ships_randomly()

        self.ai = SmartAI()
        self.player_turn = True
        self.game_over = False

        self.player_shots = 0
        self.player_hits = 0
        self.enemy_shots = 0
        self.enemy_hits = 0

    # ---------- Construction de l'interface ----------

    def _build_ui(self):
        # Barre de statut
        self.status_var = tk.StringVar(value="À ton tour ! Clique sur la grille de l'ennemi.")
        tk.Label(
            self.root, textvariable=self.status_var,
            font=("Helvetica", 13, "bold"),
            bg="#f0f0f0", pady=10,
        ).pack()

        # Conteneur principal
        main_frame = tk.Frame(self.root, bg="#f0f0f0")
        main_frame.pack(padx=20, pady=5)

        # Grille du joueur (gauche)
        self.player_buttons = self._build_grid_panel(
            main_frame, "Ta flotte", side=tk.LEFT, clickable=False,
        )

        # Grille de l'ennemi (droite)
        self.enemy_buttons = self._build_grid_panel(
            main_frame, "Flotte ennemie", side=tk.RIGHT, clickable=True,
        )

        # Frame des stats
        stats_frame = tk.Frame(self.root, bg="#f0f0f0")
        stats_frame.pack(pady=5)

        self.player_stats_var = tk.StringVar()
        self.enemy_stats_var = tk.StringVar()
        tk.Label(
            stats_frame, textvariable=self.player_stats_var,
            font=("Helvetica", 10), bg="#f0f0f0", width=30,
        ).pack(side=tk.LEFT, padx=10)
        tk.Label(
            stats_frame, textvariable=self.enemy_stats_var,
            font=("Helvetica", 10), bg="#f0f0f0", width=30,
        ).pack(side=tk.RIGHT, padx=10)

        # Bouton nouvelle partie
        tk.Button(
            self.root, text="Nouvelle partie",
            font=("Helvetica", 11, "bold"),
            bg="#FF9800", fg="white", width=15,
            command=self._restart,
        ).pack(pady=10)

    def _build_grid_panel(self, parent, title, side, clickable):
        """Construit un panneau (titre + grille avec coordonnées)."""
        frame = tk.Frame(parent, bg="#f0f0f0")
        frame.pack(side=side, padx=20)

        tk.Label(
            frame, text=title, font=("Helvetica", 12, "bold"),
            bg="#f0f0f0",
        ).pack(pady=5)

        grid_frame = tk.Frame(frame, bg="#f0f0f0")
        grid_frame.pack()

        # Coin vide en haut à gauche
        tk.Label(
            grid_frame, text="", width=2, height=1, bg="#f0f0f0",
        ).grid(row=0, column=0)

        # Lettres A-J en haut
        for j in range(GRID_SIZE):
            tk.Label(
                grid_frame, text=chr(ord("A") + j),
                width=2, height=1, bg="#f0f0f0",
                font=("Helvetica", 9, "bold"),
            ).grid(row=0, column=j + 1)

        # Chiffres 1-10 à gauche + cases
        buttons = [[None] * GRID_SIZE for _ in range(GRID_SIZE)]
        for i in range(GRID_SIZE):
            tk.Label(
                grid_frame, text=str(i + 1),
                width=2, height=1, bg="#f0f0f0",
                font=("Helvetica", 9, "bold"),
            ).grid(row=i + 1, column=0)

            for j in range(GRID_SIZE):
                if clickable:
                    btn = tk.Button(
                        grid_frame, width=2, height=1,
                        bg="#1976D2", relief="raised", bd=1,
                        command=lambda x=i, y=j: self._on_enemy_click(x, y),
                    )
                else:
                    btn = tk.Label(
                        grid_frame, width=2, height=1,
                        bg="#1976D2", relief="raised", bd=1,
                    )
                btn.grid(row=i + 1, column=j + 1, padx=1, pady=1)
                buttons[i][j] = btn

        return buttons

    # ---------- Affichage ----------

    def _refresh_display(self):
        # Côté joueur : navires visibles
        for i in range(GRID_SIZE):
            for j in range(GRID_SIZE):
                state = self.player_board.grid[i][j]
                ship = self.player_board.has_ship_at(i, j)

                if state == HIT:
                    # Distinction touché / coulé
                    if ship and ship.is_sunk():
                        bg = "#000000"  # noir = coulé
                    else:
                        bg = "#D32F2F"  # rouge = touché
                elif state == MISS:
                    bg = "#FFFFFF"
                elif ship:
                    bg = "#616161"  # gris = navire intact
                else:
                    bg = "#1976D2"

                self.player_buttons[i][j].configure(bg=bg)

        # Côté ennemi : navires cachés (sauf si touchés/coulés)
        for i in range(GRID_SIZE):
            for j in range(GRID_SIZE):
                state = self.enemy_board.grid[i][j]
                ship = self.enemy_board.has_ship_at(i, j)
                btn = self.enemy_buttons[i][j]

                if state == HIT:
                    if ship and ship.is_sunk():
                        bg = "#000000"
                    else:
                        bg = "#D32F2F"
                    btn.configure(bg=bg, state="disabled", disabledforeground="white")
                elif state == MISS:
                    btn.configure(bg="#FFFFFF", state="disabled")
                else:
                    btn.configure(bg="#1976D2", state="normal")

        # Stats
        p_acc = (self.player_hits / self.player_shots * 100) if self.player_shots else 0
        e_acc = (self.enemy_hits / self.enemy_shots * 100) if self.enemy_shots else 0
        self.player_stats_var.set(
            f"Tes tirs : {self.player_shots} | Touchés : {self.player_hits} ({p_acc:.0f}%)"
        )
        self.enemy_stats_var.set(
            f"Tirs ennemis : {self.enemy_shots} | Touchés : {self.enemy_hits} ({e_acc:.0f}%)"
        )

    # ---------- Logique de tour ----------

    def _on_enemy_click(self, x, y):
        if self.game_over or not self.player_turn:
            return

        result, ship = self.enemy_board.receive_shot(x, y)
        if result == "already":
            return

        self.player_shots += 1
        if result == "hit":
            self.player_hits += 1
            if ship.is_sunk():
                self.status_var.set(f"Tu as coulé le {ship.name} ennemi !")
            else:
                self.status_var.set("Touché !")
        else:
            self.status_var.set("Manqué.")

        self._refresh_display()

        if self.enemy_board.all_sunk():
            self.status_var.set("Victoire ! Toute la flotte ennemie est coulée.")
            self.game_over = True
            messagebox.showinfo(
                "Bataille Navale",
                f"Bravo, tu as gagné en {self.player_shots} tirs !",
            )
            return

        self.player_turn = False
        self.root.after(800, self._ai_turn)

    def _ai_turn(self):
        if self.game_over:
            return

        shot = self.ai.next_shot()
        if shot is None:
            return

        x, y = shot
        result, ship = self.player_board.receive_shot(x, y)

        self.enemy_shots += 1
        ship_sunk = False
        if result == "hit":
            self.enemy_hits += 1
            ship_sunk = ship.is_sunk()
            if ship_sunk:
                self.status_var.set(f"L'ennemi a coulé ton {ship.name} !")
            else:
                self.status_var.set("L'ennemi t'a touché !")
        else:
            self.status_var.set("L'ennemi a manqué. À toi !")

        self.ai.report_result(shot, result, ship_sunk)
        self._refresh_display()

        if self.player_board.all_sunk():
            self.status_var.set("Défaite. Ta flotte est entièrement coulée.")
            self.game_over = True
            messagebox.showinfo("Bataille Navale", "Dommage, tu as perdu !")
            return

        self.player_turn = True

    # ---------- Redémarrage ----------

    def _restart(self):
        self._init_game_state()
        self._refresh_display()
        self.status_var.set("Nouvelle partie ! À ton tour.")


if __name__ == "__main__":
    root = tk.Tk()
    BattleshipGame(root)
    root.mainloop()