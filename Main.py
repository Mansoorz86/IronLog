import os
import sqlite3
import calendar
import shutil
from datetime import datetime, date
from contextlib import contextmanager

from kivy.app import App
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.uix.checkbox import CheckBox
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.filechooser import FileChooserListView
from kivy.graphics import Color, Rectangle


BG = (0.055, 0.063, 0.08, 1)
CARD = (0.12, 0.14, 0.17, 1)
GREEN = (0.72, 0.95, 0.42, 1)
WHITE = (0.95, 0.96, 0.98, 1)
GRAY = (0.55, 0.59, 0.65, 1)
RED = (0.85, 0.25, 0.25, 1)


class IronLogApp(App):

    def build(self):
        Window.size = (420, 800)
        Window.clearcolor = BG

        os.makedirs(self.user_data_dir, exist_ok=True)
        self.db_path = os.path.join(
            self.user_data_dir, "ironlog.db"
        )

        self.init_database()

        self.root_layout = BoxLayout(
            orientation="vertical",
            padding=dp(18),
            spacing=dp(12)
        )

        self.show_home()
        return self.root_layout

    # DATABASE

    @contextmanager
    def database(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_database(self):
        with self.database() as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS exercises (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE
                )
            """)

            exercise_columns = {row[1] for row in conn.execute("PRAGMA table_info(exercises)")}
            if "description" not in exercise_columns:
                conn.execute("ALTER TABLE exercises ADD COLUMN description TEXT DEFAULT ''")
            if "media_path" not in exercise_columns:
                conn.execute("ALTER TABLE exercises ADD COLUMN media_path TEXT DEFAULT ''")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS programs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workout_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    program_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(program_id)
                        REFERENCES programs(id)
                        ON DELETE CASCADE
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS day_exercises (
                    day_id INTEGER NOT NULL,
                    exercise_id INTEGER NOT NULL,
                    position INTEGER NOT NULL DEFAULT 0,

                    PRIMARY KEY(day_id, exercise_id),

                    FOREIGN KEY(day_id)
                        REFERENCES workout_days(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY(exercise_id)
                        REFERENCES exercises(id)
                        ON DELETE CASCADE
                )
            """)

            # WORKOUT TEMPLATES

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workouts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workout_exercises (
                    workout_id INTEGER NOT NULL,
                    exercise_id INTEGER NOT NULL,
                    position INTEGER NOT NULL DEFAULT 0,

                    PRIMARY KEY (workout_id, exercise_id),

                    FOREIGN KEY(workout_id)
                        REFERENCES workouts(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY(exercise_id)
                        REFERENCES exercises(id)
                        ON DELETE CASCADE
                )
            """)

            # WORKOUT SESSIONS

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workout_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workout_id INTEGER,
                    workout_name TEXT,
                    workout_date TEXT NOT NULL,
                    started_at TEXT,
                    ended_at TEXT,
                    status TEXT DEFAULT 'in_progress',

                    FOREIGN KEY(workout_id)
                        REFERENCES workouts(id)
                        ON DELETE SET NULL
                )
            """)

            # EXERCISES PER SESSION

            conn.execute("""
                CREATE TABLE IF NOT EXISTS session_exercises (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    exercise_id INTEGER,
                    exercise_name TEXT NOT NULL,
                    position INTEGER DEFAULT 0,
                    started_at TEXT,
                    ended_at TEXT,

                    FOREIGN KEY(session_id)
                        REFERENCES workout_sessions(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY(exercise_id)
                        REFERENCES exercises(id)
                        ON DELETE SET NULL
                )
            """)

            # SET RECORDS

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workout_sets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_exercise_id INTEGER NOT NULL,
                    set_number INTEGER NOT NULL,
                    weight REAL NOT NULL,
                    reps INTEGER NOT NULL,
                    logged_at TEXT NOT NULL,

                    FOREIGN KEY(session_exercise_id)
                        REFERENCES session_exercises(id)
                        ON DELETE CASCADE,

                    UNIQUE(session_exercise_id, set_number)
                )
            """)


    # DATABASE QUERIES

    def get_exercises(self):
        with self.database() as conn:
            return conn.execute("""
                SELECT id, name
                FROM exercises
                ORDER BY name
            """).fetchall()

    def get_programs(self):
        with self.database() as conn:
            return conn.execute("""
                SELECT id, name
                FROM programs
                ORDER BY id
            """).fetchall()

    def get_days(self, program_id):
        with self.database() as conn:
            return conn.execute("""
                SELECT id, name
                FROM workout_days
                WHERE program_id=?
                ORDER BY position, id
            """, (program_id,)).fetchall()

    def get_day_exercises(self, day_id):
        with self.database() as conn:
            return conn.execute("""
                SELECT e.id, e.name
                FROM day_exercises de
                JOIN exercises e ON e.id=de.exercise_id
                WHERE de.day_id=?
                ORDER BY de.position, e.name
            """, (day_id,)).fetchall()


    def get_workouts(self):
        with self.database() as conn:
            return conn.execute("""
                SELECT id, name
                FROM workouts
                ORDER BY name COLLATE NOCASE
            """).fetchall()

    def get_workout_exercises(self, workout_id):
        with self.database() as conn:
            return conn.execute("""
                SELECT e.id, e.name
                FROM workout_exercises we
                JOIN exercises e ON e.id=we.exercise_id
                WHERE we.workout_id=?
                ORDER BY we.position, e.name
            """, (workout_id,)).fetchall()

    # UI HELPERS

    def clear_screen(self):
        self.root_layout.clear_widgets()
        self.root_layout.canvas.before.clear()

    def add_home_background(self):
        background_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "home_background.jpg"
        )

        if os.path.exists(background_path):
            with self.root_layout.canvas.before:
                self.home_bg_color = Color(1, 1, 1, 1)
                self.home_bg_rect = Rectangle(
                    source=background_path,
                    pos=self.root_layout.pos,
                    size=self.root_layout.size
                )
                self.home_overlay_color = Color(0, 0, 0, 0.22)
                self.home_overlay_rect = Rectangle(
                    pos=self.root_layout.pos,
                    size=self.root_layout.size
                )

            def update_background(*args):
                self.home_bg_rect.pos = self.root_layout.pos
                self.home_bg_rect.size = self.root_layout.size
                self.home_overlay_rect.pos = self.root_layout.pos
                self.home_overlay_rect.size = self.root_layout.size

            self.root_layout.bind(
                pos=update_background,
                size=update_background
            )

    def add_label(self, text, size=16, color=WHITE, height=45):
        label = Label(
            text=text,
            font_size=dp(size),
            color=color,
            size_hint_y=None,
            height=dp(height),
            halign="left",
            valign="middle"
        )
        label.bind(size=label.setter("text_size"))
        self.root_layout.add_widget(label)
        return label

    def make_button(self, text, callback, color=CARD,
                    text_color=WHITE, height=55):
        btn = Button(
            text=text,
            font_size=dp(15),
            bold=True,
            color=text_color,
            background_normal="",
            background_color=color,
            size_hint_y=None,
            height=dp(height)
        )
        btn.bind(on_release=callback)
        return btn

    def add_header(self, title, back_callback):
        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(50),
            spacing=dp(10)
        )

        back = Button(
            text="BACK",
            size_hint_x=None,
            width=dp(50),
            background_normal="",
            background_color=CARD,
            color=GREEN,
            font_size=dp(23)
        )
        back.bind(on_release=back_callback)

        label = Label(
            text=title,
            color=GREEN,
            font_size=dp(21),
            bold=True,
            halign="left"
        )

        header.add_widget(back)
        header.add_widget(label)

        self.root_layout.add_widget(header)

    def make_scroll(self):
        scroll = ScrollView()

        content = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None
        )

        content.bind(
            minimum_height=content.setter("height")
        )

        scroll.add_widget(content)
        self.root_layout.add_widget(scroll)

        return content

    def open_popup(self, title, content, height=0.4):
        popup = Popup(
            title=title,
            content=content,
            size_hint=(0.9, height)
        )
        popup.open()
        return popup

    # HOME

    def show_home(self, *args):
        self.clear_screen()
        self.add_home_background()

        self.add_label("IRONLOG", 30, GREEN, 65)
        self.add_label(
            "YOUR PERSONAL WORKOUT TRACKER",
            12, GRAY, 35
        )

        self.root_layout.add_widget(Widget())

        home_button_color = (CARD[0], CARD[1], CARD[2], 0.82)

        self.root_layout.add_widget(
            self.make_button(
                "+  ADD EXERCISE",
                self.show_exercises,
                home_button_color
            )
        )

        self.root_layout.add_widget(
            self.make_button(
                "MY WORKOUTS",
                self.show_workouts,
                home_button_color
            )
        )

        self.root_layout.add_widget(
            self.make_button(
                "START WORKOUT",
                self.show_start_workout,
                home_button_color
            )
        )

        self.root_layout.add_widget(
            self.make_button(
                "EXERCISE HISTORY",
                self.show_exercise_history,
                home_button_color
            )
        )

        self.root_layout.add_widget(Widget())

        self.add_label(
            "OFFLINE  •  PRIVATE  •  YOUR DATA",
            11, GRAY, 35
        )

    # EXERCISE LIBRARY

    def show_exercises(self, *args):
        self.clear_screen()

        self.add_header("EXERCISE LIBRARY", self.show_home)

        exercises = self.get_exercises()

        self.add_label(
            f"Total exercises: {len(exercises)}",
            13, GRAY, 30
        )

        self.root_layout.add_widget(
            self.make_button(
                "+  ADD NEW EXERCISE",
                self.add_exercise,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()

        if not exercises:
            content.add_widget(
                self.list_label("No exercises yet.")
            )

        for exercise_id, name in exercises:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(55),
                spacing=dp(5)
            )

            row.add_widget(self.row_name(name))

            row.add_widget(
                self.small_button(
                    "EDIT",
                    lambda x, eid=exercise_id, n=name:
                    self.edit_exercise(eid, n)
                )
            )

            row.add_widget(
                self.small_button("INFO", lambda x, eid=exercise_id: self.edit_exercise_details(eid))
            )

            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, eid=exercise_id, n=name:
                    self.confirm_delete_exercise(eid, n),
                    RED
                )
            )

            content.add_widget(row)

    def add_exercise(self, *args):
        self.exercise_popup("ADD EXERCISE")

    def edit_exercise(self, exercise_id, old_name):
        self.exercise_popup(
            "EDIT EXERCISE",
            exercise_id,
            old_name
        )

    def exercise_popup(self, title, exercise_id=None,
                       old_name=""):

        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        name_input = TextInput(
            text=old_name,
            hint_text="Enter exercise name",
            multiline=False,
            size_hint_y=None,
            height=dp(50)
        )

        error = Label(
            text="",
            color=RED,
            size_hint_y=None,
            height=dp(25)
        )

        layout.add_widget(name_input)
        layout.add_widget(error)

        buttons = BoxLayout(
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        popup = self.open_popup(title, layout, 0.38)

        def save(instance):
            name = name_input.text.strip()

            if not name:
                error.text = "Enter an exercise name."
                return

            try:
                with self.database() as conn:
                    if exercise_id is None:
                        conn.execute(
                            "INSERT INTO exercises(name) VALUES(?)",
                            (name,)
                        )
                    else:
                        conn.execute(
                            "UPDATE exercises SET name=? WHERE id=?",
                            (name, exercise_id)
                        )

                popup.dismiss()
                self.show_exercises()

            except sqlite3.IntegrityError:
                error.text = "Exercise already exists."

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button(
                "CANCEL", lambda x: popup.dismiss()
            )
        )

        layout.add_widget(buttons)

    def confirm_delete_exercise(self, exercise_id, name):
        self.confirm_action(
            "DELETE EXERCISE",
            f"Delete '{name}' from your library?",
            lambda: self.delete_exercise(exercise_id)
        )

    def delete_exercise(self, exercise_id):
        with self.database() as conn:
            conn.execute(
                "DELETE FROM exercises WHERE id=?",
                (exercise_id,)
            )

        self.show_exercises()

    def edit_exercise_details(self, exercise_id):
        with self.database() as conn:
            row = conn.execute(
                "SELECT name, description, media_path FROM exercises WHERE id=?",
                (exercise_id,)
            ).fetchone()
        if not row:
            return
        name, description, media_path = row
        layout = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        layout.add_widget(Label(text=name, color=GREEN, size_hint_y=None, height=dp(30)))
        description_input = TextInput(
            text=description or "", hint_text="Description / technique notes",
            multiline=True, size_hint_y=None, height=dp(110),
            background_color=CARD, foreground_color=WHITE, cursor_color=GREEN
        )
        layout.add_widget(description_input)
        media_label = Label(
            text=os.path.basename(media_path) if media_path else "No media selected",
            color=GRAY, size_hint_y=None, height=dp(28)
        )
        layout.add_widget(media_label)
        preview = Image(
            source=media_path if media_path and os.path.isfile(media_path) else "",
            size_hint_y=None, height=dp(145), allow_stretch=True, keep_ratio=True
        )
        layout.add_widget(preview)

        def choose_media(*args):
            chooser_layout = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
            try:
                from kivy.utils import platform
                start_path = "/storage/emulated/0" if platform == "android" else os.path.expanduser("~")
            except Exception:
                start_path = os.path.expanduser("~")
            chooser = FileChooserListView(
                filters=["*.png", "*.jpg", "*.jpeg", "*.gif"],
                path=start_path
            )
            chooser_layout.add_widget(chooser)
            chooser_popup = self.open_popup("SELECT EXERCISE MEDIA", chooser_layout, 0.9)
            controls = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))

            def select_file(instance):
                nonlocal media_path
                if not chooser.selection:
                    return
                source = chooser.selection[0]
                if not os.path.isfile(source):
                    return
                media_dir = os.path.join(self.user_data_dir, "exercise_media")
                os.makedirs(media_dir, exist_ok=True)
                ext = os.path.splitext(source)[1].lower()
                if ext not in (".png", ".jpg", ".jpeg", ".gif"):
                    self.info_popup("UNSUPPORTED FILE", "Choose a PNG, JPG or GIF file.")
                    return
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                destination = os.path.join(media_dir, f"exercise_{exercise_id}_{stamp}{ext}")
                try:
                    shutil.copy2(source, destination)
                    media_path = destination
                    media_label.text = os.path.basename(destination)
                    preview.source = destination
                    preview.reload()
                    chooser_popup.dismiss()
                except OSError as exc:
                    self.info_popup("FILE ERROR", str(exc))

            controls.add_widget(self.make_popup_button("SELECT", select_file, GREEN, BG))
            controls.add_widget(self.make_popup_button("CANCEL", lambda x: chooser_popup.dismiss()))
            chooser_layout.add_widget(controls)

        def remove_media(*args):
            nonlocal media_path
            media_path = ""
            media_label.text = "No media selected"
            preview.source = ""
            preview.reload()

        media_buttons = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        media_buttons.add_widget(self.make_popup_button("CHOOSE PNG/JPG/GIF", choose_media, GREEN, BG))
        media_buttons.add_widget(self.make_popup_button("REMOVE MEDIA", remove_media, RED, WHITE))
        layout.add_widget(media_buttons)

        popup = self.open_popup("EXERCISE DETAILS", layout, 0.88)
        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

        def save_details(instance):
            with self.database() as conn:
                conn.execute(
                    "UPDATE exercises SET description=?, media_path=? WHERE id=?",
                    (description_input.text.strip(), media_path, exercise_id)
                )
            popup.dismiss()
            self.show_exercises()

        buttons.add_widget(self.make_popup_button("SAVE", save_details, GREEN, BG))
        buttons.add_widget(self.make_popup_button("CANCEL", lambda x: popup.dismiss()))
        layout.add_widget(buttons)

    # PROGRAM MANAGER

    def show_programs(self, *args):
        self.clear_screen()

        self.add_header("MY PROGRAMS", self.show_home)

        programs = self.get_programs()

        self.add_label(
            f"Total programs: {len(programs)}",
            13, GRAY, 30
        )

        self.root_layout.add_widget(
            self.make_button(
                "+  CREATE NEW PROGRAM",
                self.add_program,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()

        if not programs:
            content.add_widget(
                self.list_label(
                    "No programs yet.\nCreate your first program!"
                )
            )

        for program_id, name in programs:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(65),
                spacing=dp(5)
            )

            row.add_widget(
                self.row_name(
                    name,
                    lambda x, pid=program_id:
                    self.open_program(pid)
                )
            )

            row.add_widget(
                self.small_button(
                    "EDIT",
                    lambda x, pid=program_id, n=name:
                    self.edit_program(pid, n)
                )
            )

            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, pid=program_id, n=name:
                    self.confirm_delete_program(pid, n),
                    RED
                )
            )

            content.add_widget(row)

    def add_program(self, *args):
        self.program_popup("CREATE PROGRAM")

    def edit_program(self, program_id, old_name):
        self.program_popup(
            "EDIT PROGRAM",
            program_id,
            old_name
        )

    def program_popup(self, title, program_id=None,
                      old_name=""):

        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        name_input = TextInput(
            text=old_name,
            hint_text="Program name",
            multiline=False,
            size_hint_y=None,
            height=dp(50)
        )

        error = Label(
            text="",
            color=RED,
            size_hint_y=None,
            height=dp(25)
        )

        layout.add_widget(name_input)
        layout.add_widget(error)

        buttons = BoxLayout(
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        popup = self.open_popup(title, layout, 0.38)

        def save(instance):
            name = name_input.text.strip()

            if not name:
                error.text = "Enter a program name."
                return

            try:
                with self.database() as conn:
                    if program_id is None:
                        conn.execute(
                            "INSERT INTO programs(name) VALUES(?)",
                            (name,)
                        )
                    else:
                        conn.execute(
                            "UPDATE programs SET name=? WHERE id=?",
                            (name, program_id)
                        )

                popup.dismiss()
                self.show_programs()

            except sqlite3.IntegrityError:
                error.text = "Program name already exists."

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button(
                "CANCEL", lambda x: popup.dismiss()
            )
        )

        layout.add_widget(buttons)

    def confirm_delete_program(self, program_id, name):
        self.confirm_action(
            "DELETE PROGRAM",
            f"Delete '{name}' and all its workout days?",
            lambda: self.delete_program(program_id)
        )

    def delete_program(self, program_id):
        with self.database() as conn:
            conn.execute(
                "DELETE FROM programs WHERE id=?",
                (program_id,)
            )

        self.show_programs()

    # PROGRAM DETAILS / WORKOUT DAYS

    def open_program(self, program_id):
        self.current_program_id = program_id
        self.show_program_detail()

    def show_program_detail(self, *args):
        program_id = self.current_program_id

        with self.database() as conn:
            result = conn.execute(
                "SELECT name FROM programs WHERE id=?",
                (program_id,)
            ).fetchone()

        if not result:
            self.show_programs()
            return

        program_name = result[0]
        days = self.get_days(program_id)

        self.clear_screen()
        self.add_header(program_name.upper(), self.show_programs)

        self.add_label(
            f"WORKOUT DAYS: {len(days)}",
            13, GRAY, 30
        )

        self.root_layout.add_widget(
            self.make_button(
                "+  ADD WORKOUT DAY",
                self.add_day,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()

        if not days:
            content.add_widget(
                self.list_label(
                    "No workout days yet.\nAdd your first day!"
                )
            )

        for day_id, day_name in days:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(65),
                spacing=dp(5)
            )

            row.add_widget(
                self.row_name(
                    day_name,
                    lambda x, did=day_id:
                    self.open_day(did)
                )
            )

            row.add_widget(
                self.small_button(
                    "EDIT",
                    lambda x, did=day_id, n=day_name:
                    self.edit_day(did, n)
                )
            )

            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, did=day_id, n=day_name:
                    self.confirm_delete_day(did, n),
                    RED
                )
            )

            content.add_widget(row)

    def add_day(self, *args):
        self.day_popup("ADD WORKOUT DAY")

    def edit_day(self, day_id, old_name):
        self.day_popup(
            "EDIT WORKOUT DAY",
            day_id,
            old_name
        )

    def day_popup(self, title, day_id=None, old_name=""):

        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        name_input = TextInput(
            text=old_name,
            hint_text="Example: Day 1 - Chest",
            multiline=False,
            size_hint_y=None,
            height=dp(50)
        )

        layout.add_widget(name_input)

        buttons = BoxLayout(
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        popup = self.open_popup(title, layout, 0.32)

        def save(instance):
            name = name_input.text.strip()

            if not name:
                return

            with self.database() as conn:
                if day_id is None:
                    position = conn.execute(
                        """
                        SELECT COALESCE(MAX(position), -1)+1
                        FROM workout_days WHERE program_id=?
                        """,
                        (self.current_program_id,)
                    ).fetchone()[0]

                    conn.execute(
                        """
                        INSERT INTO workout_days
                        (program_id, name, position)
                        VALUES (?, ?, ?)
                        """,
                        (self.current_program_id, name, position)
                    )
                else:
                    conn.execute(
                        "UPDATE workout_days SET name=? WHERE id=?",
                        (name, day_id)
                    )

            popup.dismiss()
            self.show_program_detail()

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button(
                "CANCEL", lambda x: popup.dismiss()
            )
        )

        layout.add_widget(buttons)

    def confirm_delete_day(self, day_id, name):
        self.confirm_action(
            "DELETE WORKOUT DAY",
            f"Delete '{name}' and its exercise assignments?",
            lambda: self.delete_day(day_id)
        )

    def delete_day(self, day_id):
        with self.database() as conn:
            conn.execute(
                "DELETE FROM workout_days WHERE id=?",
                (day_id,)
            )

        self.show_program_detail()

    # DAY EXERCISES

    def open_day(self, day_id):
        self.current_day_id = day_id
        self.show_day_detail()

    def show_day_detail(self, *args):
        day_id = self.current_day_id

        with self.database() as conn:
            result = conn.execute(
                "SELECT name FROM workout_days WHERE id=?",
                (day_id,)
            ).fetchone()

        if not result:
            self.show_program_detail()
            return

        day_name = result[0]
        exercises = self.get_day_exercises(day_id)

        self.clear_screen()
        self.add_header(day_name.upper(), self.show_program_detail)

        self.add_label(
            f"EXERCISES: {len(exercises)}",
            13, GRAY, 30
        )

        self.root_layout.add_widget(
            self.make_button(
                "+  SELECT EXERCISES",
                self.select_exercises,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()

        if not exercises:
            content.add_widget(
                self.list_label(
                    "No exercises assigned yet."
                )
            )

        for index, (exercise_id, name) in enumerate(exercises):
            row = BoxLayout(
                size_hint_y=None,
                height=dp(55),
                spacing=dp(4)
            )

            row.add_widget(self.row_name(name))

            row.add_widget(
                self.small_button(
                    "↑",
                    lambda x, i=index:
                    self.move_exercise(i, -1)
                )
            )

            row.add_widget(
                self.small_button(
                    "↓",
                    lambda x, i=index:
                    self.move_exercise(i, 1)
                )
            )

            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, eid=exercise_id:
                    self.remove_day_exercise(eid),
                    RED
                )
            )

            content.add_widget(row)

    def select_exercises(self, *args):
        exercises = self.get_exercises()

        if not exercises:
            self.info_popup(
                "NO EXERCISES",
                "Add exercises to your Exercise Library first."
            )
            return

        assigned = self.get_day_exercises(
            self.current_day_id
        )

        assigned_ids = {eid for eid, name in assigned}

        layout = BoxLayout(
            orientation="vertical",
            padding=dp(12),
            spacing=dp(8)
        )

        scroll = ScrollView()

        items = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(5)
        )
        items.bind(minimum_height=items.setter("height"))

        checks = {}

        for exercise_id, name in exercises:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(48)
            )

            label = Label(
                text=name,
                color=WHITE,
                halign="left"
            )

            check = CheckBox(
                size_hint_x=None,
                width=dp(50),
                active=exercise_id in assigned_ids
            )

            checks[exercise_id] = check

            row.add_widget(label)
            row.add_widget(check)
            items.add_widget(row)

        scroll.add_widget(items)
        layout.add_widget(scroll)

        buttons = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            spacing=dp(8)
        )

        popup = self.open_popup(
            "SELECT EXERCISES",
            layout,
            0.8
        )

        def save(instance):
            selected = [
                eid for eid, check in checks.items()
                if check.active
            ]

            with self.database() as conn:
                current = conn.execute(
                    """
                    SELECT exercise_id
                    FROM day_exercises
                    WHERE day_id=?
                    """,
                    (self.current_day_id,)
                ).fetchall()

                current_ids = {row[0] for row in current}

                for eid in selected:
                    if eid not in current_ids:
                        position = conn.execute(
                            """
                            SELECT COALESCE(MAX(position), -1)+1
                            FROM day_exercises WHERE day_id=?
                            """,
                            (self.current_day_id,)
                        ).fetchone()[0]

                        conn.execute(
                            """
                            INSERT INTO day_exercises
                            (day_id, exercise_id, position)
                            VALUES (?, ?, ?)
                            """,
                            (self.current_day_id, eid, position)
                        )

                for eid in current_ids:
                    if eid not in selected:
                        conn.execute(
                            """
                            DELETE FROM day_exercises
                            WHERE day_id=? AND exercise_id=?
                            """,
                            (self.current_day_id, eid)
                        )

            popup.dismiss()
            self.show_day_detail()

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button(
                "CANCEL", lambda x: popup.dismiss()
            )
        )

        layout.add_widget(buttons)

    def remove_day_exercise(self, exercise_id):
        with self.database() as conn:
            conn.execute(
                """
                DELETE FROM day_exercises
                WHERE day_id=? AND exercise_id=?
                """,
                (self.current_day_id, exercise_id)
            )

        self.show_day_detail()

    def move_exercise(self, index, direction):
        exercises = self.get_day_exercises(
            self.current_day_id
        )

        new_index = index + direction

        if new_index < 0 or new_index >= len(exercises):
            return

        first_id = exercises[index][0]
        second_id = exercises[new_index][0]

        with self.database() as conn:
            positions = conn.execute(
                """
                SELECT exercise_id, position
                FROM day_exercises
                WHERE day_id=?
                ORDER BY position, exercise_id
                """,
                (self.current_day_id,)
            ).fetchall()

            first_pos = positions[index][1]
            second_pos = positions[new_index][1]

            conn.execute(
                """
                UPDATE day_exercises
                SET position=?
                WHERE day_id=? AND exercise_id=?
                """,
                (second_pos, self.current_day_id, first_id)
            )

            conn.execute(
                """
                UPDATE day_exercises
                SET position=?
                WHERE day_id=? AND exercise_id=?
                """,
                (first_pos, self.current_day_id, second_id)
            )

        self.show_day_detail()

    # WORKOUT TEMPLATES

    def show_workouts(self, *args):
        self.clear_screen()
        self.add_header("MY WORKOUTS", self.show_home)

        workouts = self.get_workouts()
        self.add_label(f"Total templates: {len(workouts)}", 13, GRAY, 30)

        self.root_layout.add_widget(
            self.make_button(
                "+  CREATE WORKOUT TEMPLATE",
                self.add_workout,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()

        if not workouts:
            content.add_widget(self.list_label("No workout templates yet."))

        for workout_id, name in workouts:
            row = BoxLayout(
                size_hint_y=None,
                height=dp(60),
                spacing=dp(5)
            )
            row.add_widget(
                self.row_name(
                    f"{name}  ({len(self.get_workout_exercises(workout_id))})",
                    lambda x, wid=workout_id: self.open_workout(wid)
                )
            )
            row.add_widget(
                self.small_button(
                    "EDIT",
                    lambda x, wid=workout_id, n=name: self.workout_popup(
                        "EDIT TEMPLATE", wid, n
                    )
                )
            )
            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, wid=workout_id, n=name:
                    self.confirm_delete_workout(wid, n),
                    RED
                )
            )
            content.add_widget(row)

    def add_workout(self, *args):
        self.workout_popup("CREATE WORKOUT TEMPLATE")

    def workout_popup(self, title, workout_id=None, old_name=""):
        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )
        name_input = TextInput(
            text=old_name,
            hint_text="Workout name, e.g. A27",
            multiline=False,
            size_hint_y=None,
            height=dp(50)
        )
        error = Label(
            text="",
            color=RED,
            size_hint_y=None,
            height=dp(25)
        )
        layout.add_widget(name_input)
        layout.add_widget(error)

        buttons = BoxLayout(
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )
        popup = self.open_popup(title, layout, 0.38)

        def save(instance):
            name = name_input.text.strip()
            if not name:
                error.text = "Enter a workout name."
                return

            try:
                with self.database() as conn:
                    if workout_id is None:
                        conn.execute(
                            "INSERT INTO workouts(name) VALUES(?)",
                            (name,)
                        )
                    else:
                        conn.execute(
                            "UPDATE workouts SET name=? WHERE id=?",
                            (name, workout_id)
                        )
                popup.dismiss()
                self.show_workouts()
            except sqlite3.IntegrityError:
                error.text = "A workout with this name already exists."

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button("CANCEL", lambda x: popup.dismiss())
        )
        layout.add_widget(buttons)

    def confirm_delete_workout(self, workout_id, name):
        self.confirm_action(
            "DELETE WORKOUT",
            f"Delete '{name}' and its exercise assignments?",
            lambda: self.delete_workout(workout_id)
        )

    def delete_workout(self, workout_id):
        with self.database() as conn:
            conn.execute("DELETE FROM workouts WHERE id=?", (workout_id,))
        self.show_workouts()

    def open_workout(self, workout_id):
        self.current_workout_id = workout_id
        self.show_workout_detail()

    def show_workout_detail(self, *args):
        workout_id = self.current_workout_id
        with self.database() as conn:
            result = conn.execute(
                "SELECT name FROM workouts WHERE id=?",
                (workout_id,)
            ).fetchone()

        if not result:
            self.show_workouts()
            return

        workout_name = result[0]
        exercises = self.get_workout_exercises(workout_id)

        self.clear_screen()
        self.add_header(workout_name.upper(), self.show_workouts)
        self.add_label(f"EXERCISES: {len(exercises)}", 13, GRAY, 30)

        self.root_layout.add_widget(
            self.make_button(
                "+  SELECT EXERCISES",
                self.select_workout_exercises,
                GREEN,
                BG
            )
        )

        content = self.make_scroll()
        if not exercises:
            content.add_widget(
                self.list_label("No exercises assigned to this workout.")
            )

        for index, (exercise_id, name) in enumerate(exercises):
            row = BoxLayout(
                size_hint_y=None,
                height=dp(55),
                spacing=dp(4)
            )
            row.add_widget(self.row_name(name))
            row.add_widget(
                self.small_button(
                    "↑",
                    lambda x, i=index: self.move_workout_exercise(i, -1)
                )
            )
            row.add_widget(
                self.small_button(
                    "↓",
                    lambda x, i=index: self.move_workout_exercise(i, 1)
                )
            )
            row.add_widget(
                self.small_button(
                    "X",
                    lambda x, eid=exercise_id:
                    self.remove_workout_exercise(eid),
                    RED
                )
            )
            content.add_widget(row)

    def select_workout_exercises(self, *args):
        exercises = self.get_exercises()
        if not exercises:
            self.info_popup(
                "NO EXERCISES",
                "Add exercises to your Exercise Library first."
            )
            return

        assigned = self.get_workout_exercises(self.current_workout_id)
        assigned_ids = {eid for eid, name in assigned}

        layout = BoxLayout(
            orientation="vertical",
            padding=dp(12),
            spacing=dp(8)
        )
        scroll = ScrollView()
        items = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(5)
        )
        items.bind(minimum_height=items.setter("height"))
        checks = {}

        for exercise_id, name in exercises:
            row = BoxLayout(size_hint_y=None, height=dp(48))
            label = Label(text=name, color=WHITE, halign="left")
            check = CheckBox(
                size_hint_x=None,
                width=dp(50),
                active=exercise_id in assigned_ids
            )
            checks[exercise_id] = check
            row.add_widget(label)
            row.add_widget(check)
            items.add_widget(row)

        scroll.add_widget(items)
        layout.add_widget(scroll)

        buttons = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            spacing=dp(8)
        )
        popup = self.open_popup("SELECT EXERCISES", layout, 0.8)

        def save(instance):
            selected_ids = {
                eid for eid, check in checks.items() if check.active
            }
            # Keep the existing template order; append newly selected items.
            selected = [
                eid for eid, name in assigned if eid in selected_ids
            ]
            selected.extend(
                eid for eid, name in exercises
                if eid in selected_ids and eid not in selected
            )

            with self.database() as conn:
                current_rows = conn.execute(
                    """
                    SELECT exercise_id, position
                    FROM workout_exercises
                    WHERE workout_id=?
                    """,
                    (self.current_workout_id,)
                ).fetchall()
                current_positions = {
                    eid: position for eid, position in current_rows
                }

                for eid in selected:
                    if eid not in current_positions:
                        position = max(current_positions.values(), default=-1) + 1
                        conn.execute(
                            """
                            INSERT INTO workout_exercises
                                (workout_id, exercise_id, position)
                            VALUES (?, ?, ?)
                            """,
                            (self.current_workout_id, eid, position)
                        )
                        current_positions[eid] = position

                for eid in list(current_positions):
                    if eid not in selected:
                        conn.execute(
                            """
                            DELETE FROM workout_exercises
                            WHERE workout_id=? AND exercise_id=?
                            """,
                            (self.current_workout_id, eid)
                        )

                # Compact positions while preserving the selected order.
                for position, eid in enumerate(selected):
                    conn.execute(
                        """
                        UPDATE workout_exercises
                        SET position=?
                        WHERE workout_id=? AND exercise_id=?
                        """,
                        (position, self.current_workout_id, eid)
                    )

            popup.dismiss()
            self.show_workout_detail()

        buttons.add_widget(
            self.make_popup_button("SAVE", save, GREEN, BG)
        )
        buttons.add_widget(
            self.make_popup_button("CANCEL", lambda x: popup.dismiss())
        )
        layout.add_widget(buttons)

    def remove_workout_exercise(self, exercise_id):
        with self.database() as conn:
            conn.execute(
                """
                DELETE FROM workout_exercises
                WHERE workout_id=? AND exercise_id=?
                """,
                (self.current_workout_id, exercise_id)
            )
            rows = conn.execute(
                """
                SELECT exercise_id
                FROM workout_exercises
                WHERE workout_id=?
                ORDER BY position, exercise_id
                """,
                (self.current_workout_id,)
            ).fetchall()
            for position, (eid,) in enumerate(rows):
                conn.execute(
                    """
                    UPDATE workout_exercises SET position=?
                    WHERE workout_id=? AND exercise_id=?
                    """,
                    (position, self.current_workout_id, eid)
                )
        self.show_workout_detail()

    def move_workout_exercise(self, index, direction):
        exercises = self.get_workout_exercises(self.current_workout_id)
        new_index = index + direction
        if new_index < 0 or new_index >= len(exercises):
            return

        first_id = exercises[index][0]
        second_id = exercises[new_index][0]

        with self.database() as conn:
            rows = conn.execute(
                """
                SELECT exercise_id, position
                FROM workout_exercises
                WHERE workout_id=?
                ORDER BY position, exercise_id
                """,
                (self.current_workout_id,)
            ).fetchall()
            first_pos = rows[index][1]
            second_pos = rows[new_index][1]

            conn.execute(
                """
                UPDATE workout_exercises SET position=?
                WHERE workout_id=? AND exercise_id=?
                """,
                (second_pos, self.current_workout_id, first_id)
            )
            conn.execute(
                """
                UPDATE workout_exercises SET position=?
                WHERE workout_id=? AND exercise_id=?
                """,
                (first_pos, self.current_workout_id, second_id)
            )

        self.show_workout_detail()

    def show_start_workout(self, *args):
        self.clear_screen()
        self.add_header("START WORKOUT", self.show_home)
        self.add_label("CHOOSE A TEMPLATE", 13, GRAY, 30)

        date_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        date_row.add_widget(Label(text="Workout date", color=WHITE, size_hint_x=0.34))
        self.session_date_input = TextInput(
            text=date.today().isoformat(), multiline=False,
            hint_text="YYYY-MM-DD", size_hint_x=0.50,
            background_color=CARD, foreground_color=WHITE,
            cursor_color=GREEN
        )
        date_row.add_widget(self.session_date_input)
        date_button = self.make_popup_button("DATE", self.open_date_picker, GREEN, BG)
        date_button.size_hint_x = 0.16
        date_row.add_widget(date_button)
        self.root_layout.add_widget(date_row)

        self.add_label("Tap a template below to start", 12, GRAY, 28)
        content = self.make_scroll()
        workouts = self.get_workouts()
        if not workouts:
            content.add_widget(self.list_label("No workout templates available."))
        for workout_id, name in workouts:
            count = len(self.get_workout_exercises(workout_id))
            content.add_widget(self.row_name(
                f"{name}  •  {count} exercises  •  START",
                lambda x, wid=workout_id: self.create_workout_session(wid)
            ))

    def open_date_picker(self, *args):
        try:
            selected = datetime.strptime(self.session_date_input.text.strip(), "%Y-%m-%d").date()
        except ValueError:
            selected = date.today()
        self.calendar_month = selected.month
        self.calendar_year = selected.year
        self._render_date_picker()

    def _render_date_picker(self):
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        navigation = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        navigation.add_widget(self.make_popup_button("PREV", self.previous_calendar_month))
        month_label = Label(
            text=f"{calendar.month_name[self.calendar_month]} {self.calendar_year}",
            color=GREEN, bold=True
        )
        navigation.add_widget(month_label)
        navigation.add_widget(self.make_popup_button("NEXT", self.next_calendar_month))
        layout.add_widget(navigation)

        grid = GridLayout(cols=7, spacing=dp(3), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for day_name in ("M", "T", "W", "T", "F", "S", "S"):
            grid.add_widget(Label(text=day_name, color=GRAY, size_hint_y=None, height=dp(30)))
        month_weeks = calendar.monthcalendar(self.calendar_year, self.calendar_month)
        for week in month_weeks:
            for day_number in week:
                if day_number == 0:
                    grid.add_widget(Widget(size_hint_y=None, height=dp(42)))
                else:
                    grid.add_widget(self.make_popup_button(
                        str(day_number),
                        lambda x, d=day_number: self.choose_session_date(d),
                        CARD, WHITE
                    ))
                    grid.children[0].size_hint_y = None
                    grid.children[0].height = dp(42)
        layout.add_widget(grid)
        layout.add_widget(self.make_popup_button("TODAY", self.choose_today, GREEN, BG))
        self.date_picker_popup = self.open_popup("SELECT DATE", layout, 0.72)

    def previous_calendar_month(self, *args):
        if self.calendar_month == 1:
            self.calendar_month, self.calendar_year = 12, self.calendar_year - 1
        else:
            self.calendar_month -= 1
        self.date_picker_popup.dismiss()
        self._render_date_picker()

    def next_calendar_month(self, *args):
        if self.calendar_month == 12:
            self.calendar_month, self.calendar_year = 1, self.calendar_year + 1
        else:
            self.calendar_month += 1
        self.date_picker_popup.dismiss()
        self._render_date_picker()

    def choose_session_date(self, day_number):
        self.session_date_input.text = date(
            self.calendar_year, self.calendar_month, day_number
        ).isoformat()
        self.date_picker_popup.dismiss()

    def choose_today(self, *args):
        self.session_date_input.text = date.today().isoformat()
        self.date_picker_popup.dismiss()

    def create_workout_session(self, workout_id):
        date_text = self.session_date_input.text.strip()
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            self.info_popup("INVALID DATE", "Enter the date as YYYY-MM-DD.")
            return

        with self.database() as conn:
            workout = conn.execute(
                "SELECT name FROM workouts WHERE id=?", (workout_id,)
            ).fetchone()
            if not workout:
                self.info_popup("ERROR", "This workout template no longer exists.")
                return
            cur = conn.execute("""                INSERT INTO workout_sessions
                (workout_id, workout_name, workout_date, status)
                VALUES (?, ?, ?, 'in_progress')
            """, (workout_id, workout[0], date_text))
            session_id = cur.lastrowid
            exercises = conn.execute("""                SELECT e.id, e.name
                FROM workout_exercises we
                JOIN exercises e ON e.id=we.exercise_id
                WHERE we.workout_id=? ORDER BY we.position, e.name
            """, (workout_id,)).fetchall()
            for position, (exercise_id, exercise_name) in enumerate(exercises):
                conn.execute("""                    INSERT INTO session_exercises
                    (session_id, exercise_id, exercise_name, position)
                    VALUES (?, ?, ?, ?)
                """, (session_id, exercise_id, exercise_name, position))

        self.open_session(session_id)

    def open_session(self, session_id, *args):
        self.current_session_id = session_id
        with self.database() as conn:
            row = conn.execute("""
                SELECT workout_name, workout_date, started_at, ended_at, status
                FROM workout_sessions WHERE id=?
            """, (session_id,)).fetchone()
        if not row:
            self.show_home()
            return

        workout_name, workout_date, started_at, ended_at, status = row
        self.clear_screen()
        self.add_header(workout_name or "WORKOUT", self.show_home)

        if started_at:
            start_dt = datetime.fromisoformat(started_at)
            end_dt = datetime.fromisoformat(ended_at) if ended_at else datetime.now()
            elapsed = max(0, int((end_dt - start_dt).total_seconds()))
            duration = f"{elapsed // 3600:02d}:{(elapsed % 3600) // 60:02d}:{elapsed % 60:02d}"
        else:
            duration = "Not started yet"

        self.add_label(f"{workout_date}     •     {status.upper()}", 13, GRAY, 28)
        self.add_label(f"Workout duration: {duration}", 13, GREEN, 30)

        if status == "in_progress":
            actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            actions.add_widget(self.make_popup_button(
                "+ ADD EXERCISE", self.show_add_session_exercise, GREEN, BG
            ))
            actions.add_widget(self.make_popup_button(
                "FINISH WORKOUT", self.finish_workout, RED, WHITE
            ))
            self.root_layout.add_widget(actions)

        content = self.make_scroll()
        with self.database() as conn:
            exercises = conn.execute("""
                SELECT id, exercise_name, started_at, ended_at
                FROM session_exercises
                WHERE session_id=? ORDER BY position, id
            """, (session_id,)).fetchall()

        if not exercises:
            content.add_widget(self.list_label("No exercises in this workout."))

        for exercise_id, exercise_name, started, finished in exercises:
            with self.database() as conn:
                set_count = conn.execute("""
                    SELECT COUNT(*) FROM workout_sets
                    WHERE session_exercise_id=?
                """, (exercise_id,)).fetchone()[0]

            state = "FINISHED" if finished else ("IN PROGRESS" if set_count else "NOT STARTED")
            content.add_widget(self.row_name(
                f"{exercise_name}\n{set_count} sets  •  {state}",
                lambda x, eid=exercise_id: self.open_session_exercise(eid)
            ))

    def open_session_exercise(self, session_exercise_id, *args):
        self.current_session_exercise_id = session_exercise_id
        with self.database() as conn:
            exercise = conn.execute("""
                SELECT se.session_id, se.exercise_name, se.started_at, se.ended_at,
                       ws.status, ws.workout_date, se.exercise_id
                FROM session_exercises se
                JOIN workout_sessions ws ON ws.id=se.session_id
                WHERE se.id=?
            """, (session_exercise_id,)).fetchone()
            sets = conn.execute("""
                SELECT id, set_number, weight, reps, logged_at
                FROM workout_sets
                WHERE session_exercise_id=? ORDER BY set_number
            """, (session_exercise_id,)).fetchall()

        if not exercise:
            self.open_session(self.current_session_id)
            return

        session_id, name, started_at, ended_at, session_status, workout_date, exercise_id = exercise
        self.current_session_id = session_id
        self.clear_screen()
        self.add_header(name.upper(), lambda x: self.open_session(session_id))
        self.add_label(workout_date, 13, GRAY, 25)
        if exercise_id is not None:
            with self.database() as conn:
                details = conn.execute(
                    "SELECT description, media_path FROM exercises WHERE id=?",
                    (exercise_id,)
                ).fetchone()
            if details:
                description, media_path = details
                if media_path and os.path.isfile(media_path):
                    self.root_layout.add_widget(Image(
                        source=media_path, size_hint_y=None, height=dp(145),
                        allow_stretch=True, keep_ratio=True
                    ))
                if description:
                    self.add_label(description, 13, WHITE, 70)

        total_volume = sum(weight * reps for _, _, weight, reps, _ in sets)
        best_weight = max((weight for _, _, weight, _, _ in sets), default=0)
        current_seconds = 0
        if len(sets) >= 2:
            first_logged = datetime.fromisoformat(min(row[4] for row in sets))
            last_logged = datetime.fromisoformat(max(row[4] for row in sets))
            current_seconds = max(0, int((last_logged - first_logged).total_seconds()))
        current_score = (total_volume / current_seconds * 100) if current_seconds > 0 else None
        score_text = f"{current_score:,.1f}" if current_score is not None else "—"
        self.add_label(
            f"TOTAL VOLUME: {total_volume:,.1f} kg-reps  •  BEST: {best_weight:g} kg",
            12, GREEN, 30
        )
        self.add_label(
            f"SCORE: {score_text}  [volume ÷ seconds × 100]",
            12, GREEN, 28
        )

        # Show the most recent previous result for this exercise.
        if exercise_id is not None:
            with self.database() as conn:
                previous = conn.execute("""
                    SELECT ws.workout_date,
                           COUNT(wset.id),
                           COALESCE(SUM(wset.weight * wset.reps), 0),
                           COALESCE(MAX(wset.weight), 0),
                           MIN(wset.logged_at),
                           MAX(wset.logged_at)
                    FROM session_exercises se
                    JOIN workout_sessions ws ON ws.id=se.session_id
                    JOIN workout_sets wset ON wset.session_exercise_id=se.id
                    WHERE se.exercise_id=? AND se.id<>?
                    GROUP BY se.id
                    ORDER BY ws.workout_date DESC, se.id DESC
                    LIMIT 1
                """, (exercise_id, session_exercise_id)).fetchone()
            if previous:
                prev_date, prev_sets, prev_volume, prev_best, prev_first, prev_last = previous
                self.add_label(
                    f"LAST LOG ({prev_date}): {prev_volume:,.1f} kg-reps",
                    12, GRAY, 28
                )

        content = self.make_scroll()
        if sets:
            for set_id, number, weight, reps, logged_at in sets:
                set_row = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(5))
                set_row.add_widget(self.row_name(
                    f"SET {number}     {weight:g} kg × {reps} reps\n{logged_at[11:16]}"
                ))
                set_row.add_widget(self.small_button(
                    "EDIT",
                    lambda x, sid=set_id, n=number, w=weight, r=reps, t=logged_at:
                        self.edit_workout_set(sid, session_exercise_id, n, w, r, t)
                ))
                set_row.add_widget(self.small_button(
                    "DEL",
                    lambda x, sid=set_id: self.confirm_delete_set(sid, session_exercise_id),
                    RED
                ))
                content.add_widget(set_row)
        else:
            content.add_widget(self.list_label("No sets logged yet. Add your first set below."))

        if session_status == "in_progress" and not ended_at:
            self.add_label("LOG NEW SET", 13, GRAY, 28)
            entry = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
            weight_input = TextInput(
                hint_text="Weight (kg)", multiline=False, input_filter="float",
                background_color=CARD, foreground_color=WHITE
            )
            reps_input = TextInput(
                hint_text="Reps", multiline=False, input_filter="int",
                background_color=CARD, foreground_color=WHITE
            )
            entry.add_widget(weight_input)
            entry.add_widget(reps_input)
            entry.add_widget(self.make_popup_button(
                "LOG SET",
                lambda x, sid=session_exercise_id, wi=weight_input, ri=reps_input:
                    self.log_workout_set(sid, wi.text, ri.text),
                GREEN, BG
            ))
            self.root_layout.add_widget(entry)

            self.root_layout.add_widget(self.make_button(
                "VIEW PROGRESS", lambda x, n=name: self.show_exercise_progress(n)
            ))
            buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            buttons.add_widget(self.make_popup_button(
                "FINISH EXERCISE",
                lambda x, sid=session_exercise_id: self.finish_exercise(sid),
                RED, WHITE
            ))
            buttons.add_widget(self.make_popup_button(
                "BACK TO LIST", lambda x: self.open_session(session_id)
            ))
            self.root_layout.add_widget(buttons)
        else:
            if started_at and ended_at:
                seconds = max(0, int((datetime.fromisoformat(ended_at) -
                                      datetime.fromisoformat(started_at)).total_seconds()))
                mins, secs = divmod(seconds, 60)
                self.add_label(f"EXERCISE TIME: {mins}m {secs}s", 13, GREEN, 30)
            self.root_layout.add_widget(self.make_button(
                "VIEW PROGRESS", lambda x, n=name: self.show_exercise_progress(n)
            ))
            self.root_layout.add_widget(self.make_button(
                "BACK TO WORKOUT", lambda x: self.open_session(session_id)
            ))

    def edit_workout_set(self, set_id, session_exercise_id, set_number, weight, reps, logged_at):
        layout = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        weight_input = TextInput(text=str(weight), hint_text="Weight (kg)", multiline=False,
                                 input_filter="float", size_hint_y=None, height=dp(48),
                                 background_color=CARD, foreground_color=WHITE)
        reps_input = TextInput(text=str(reps), hint_text="Reps", multiline=False,
                               input_filter="int", size_hint_y=None, height=dp(48),
                               background_color=CARD, foreground_color=WHITE)
        time_input = TextInput(text=logged_at, hint_text="YYYY-MM-DDTHH:MM:SS", multiline=False,
                               size_hint_y=None, height=dp(48),
                               background_color=CARD, foreground_color=WHITE)
        layout.add_widget(weight_input)
        layout.add_widget(reps_input)
        layout.add_widget(time_input)
        popup = self.open_popup(f"EDIT SET {set_number}", layout, 0.48)
        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

        def save(instance):
            try:
                new_weight = float(weight_input.text.strip())
                new_reps = int(reps_input.text.strip())
                new_time = datetime.fromisoformat(time_input.text.strip()).isoformat(timespec="seconds")
                if new_weight < 0 or new_reps <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                self.info_popup("INVALID SET", "Check weight, reps and date/time format.")
                return
            with self.database() as conn:
                conn.execute(
                    "UPDATE workout_sets SET weight=?, reps=?, logged_at=? WHERE id=?",
                    (new_weight, new_reps, new_time, set_id)
                )
                first_time, last_time = conn.execute(
                    "SELECT MIN(logged_at), MAX(logged_at) FROM workout_sets WHERE session_exercise_id=?",
                    (session_exercise_id,)
                ).fetchone()
                conn.execute(
                    "UPDATE session_exercises SET started_at=?, ended_at=CASE WHEN ended_at IS NULL THEN NULL ELSE ? END WHERE id=?",
                    (first_time, last_time, session_exercise_id)
                )
            popup.dismiss()
            self.open_session_exercise(session_exercise_id)

        buttons.add_widget(self.make_popup_button("SAVE", save, GREEN, BG))
        buttons.add_widget(self.make_popup_button("CANCEL", lambda x: popup.dismiss()))
        layout.add_widget(buttons)

    def confirm_delete_set(self, set_id, session_exercise_id):
        self.confirm_action("DELETE SET", "Delete this set?",
                            lambda: self.delete_workout_set(set_id, session_exercise_id))

    def delete_workout_set(self, set_id, session_exercise_id):
        with self.database() as conn:
            conn.execute("DELETE FROM workout_sets WHERE id=?", (set_id,))
            rows = conn.execute(
                "SELECT id FROM workout_sets WHERE session_exercise_id=? ORDER BY logged_at, id",
                (session_exercise_id,)
            ).fetchall()
            for number, (row_id,) in enumerate(rows, 1):
                conn.execute("UPDATE workout_sets SET set_number=? WHERE id=?", (number, row_id))
            first_time, last_time = conn.execute(
                "SELECT MIN(logged_at), MAX(logged_at) FROM workout_sets WHERE session_exercise_id=?",
                (session_exercise_id,)
            ).fetchone()
            conn.execute(
                "UPDATE session_exercises SET started_at=?, ended_at=CASE WHEN ended_at IS NULL THEN NULL ELSE ? END WHERE id=?",
                (first_time, last_time, session_exercise_id)
            )
        self.open_session_exercise(session_exercise_id)

    def log_workout_set(self, session_exercise_id, weight_text, reps_text):
        try:
            weight = float(weight_text.strip())
            reps = int(reps_text.strip())
            if weight < 0 or reps <= 0:
                raise ValueError
        except (ValueError, AttributeError):
            self.info_popup("INVALID SET", "Enter a valid weight (0 or more) and reps (at least 1).")
            return

        now = datetime.now().isoformat(timespec="seconds")
        with self.database() as conn:
            row = conn.execute("""
                SELECT ws.id, ws.status, se.ended_at
                FROM workout_sessions ws
                JOIN session_exercises se ON se.session_id=ws.id
                WHERE se.id=?
            """, (session_exercise_id,)).fetchone()
            if not row or row[1] != "in_progress" or row[2]:
                self.info_popup("EXERCISE CLOSED", "This exercise is already finished.")
                return

            session_id = row[0]
            next_number = conn.execute("""
                SELECT COALESCE(MAX(set_number), 0)+1
                FROM workout_sets WHERE session_exercise_id=?
            """, (session_exercise_id,)).fetchone()[0]
            conn.execute("""
                INSERT INTO workout_sets
                (session_exercise_id, set_number, weight, reps, logged_at)
                VALUES (?, ?, ?, ?, ?)
            """, (session_exercise_id, next_number, weight, reps, now))
            conn.execute("""
                UPDATE workout_sessions SET started_at=COALESCE(started_at, ?)
                WHERE id=?
            """, (now, session_id))
            conn.execute("""
                UPDATE session_exercises SET started_at=COALESCE(started_at, ?)
                WHERE id=?
            """, (now, session_exercise_id))

        self.open_session_exercise(session_exercise_id)

    def finish_exercise(self, session_exercise_id, *args):
        with self.database() as conn:
            last_set = conn.execute("""
                SELECT logged_at FROM workout_sets
                WHERE session_exercise_id=?
                ORDER BY logged_at DESC, id DESC LIMIT 1
            """, (session_exercise_id,)).fetchone()
            if not last_set:
                self.info_popup("NO SETS", "Log at least one set before finishing this exercise.")
                return
            conn.execute("""
                UPDATE session_exercises
                SET ended_at=?
                WHERE id=? AND ended_at IS NULL
            """, (last_set[0], session_exercise_id))
        self.open_session(self.current_session_id)

    def show_exercise_history(self, *args):
        self.clear_screen()
        self.add_header("EXERCISE HISTORY", self.show_home)
        self.add_label("Select an exercise to view and edit its logs", 12, GRAY, 32)

        with self.database() as conn:
            exercises = conn.execute("""
                SELECT se.exercise_name, MAX(ws.workout_date) AS last_date,
                       COUNT(DISTINCT se.id) AS log_count
                FROM session_exercises se
                JOIN workout_sessions ws ON ws.id=se.session_id
                JOIN workout_sets wset ON wset.session_exercise_id=se.id
                GROUP BY se.exercise_name
                ORDER BY se.exercise_name COLLATE NOCASE
            """).fetchall()

        content = self.make_scroll()
        if not exercises:
            content.add_widget(self.list_label("No exercise logs yet."))
            return

        for exercise_name, last_date, log_count in exercises:
            content.add_widget(self.row_name(
                f"{exercise_name}\n{log_count} logs  •  Last: {last_date}",
                lambda x, name=exercise_name: self.show_exercise_progress(name)
            ))

    def show_exercise_progress(self, exercise_name, *args):
        self.clear_screen()
        self.add_header("EXERCISE HISTORY", self.show_exercise_history)
        self.add_label(exercise_name, 18, GREEN, 38)

        with self.database() as conn:
            history = conn.execute("""
                SELECT se.id, ws.workout_date, se.started_at, se.ended_at,
                       COUNT(wset.id),
                       COALESCE(SUM(wset.weight * wset.reps), 0),
                       COALESCE(MAX(wset.weight), 0),
                       MIN(wset.logged_at),
                       MAX(wset.logged_at)
                FROM session_exercises se
                JOIN workout_sessions ws ON ws.id=se.session_id
                LEFT JOIN workout_sets wset ON wset.session_exercise_id=se.id
                WHERE se.exercise_name=?
                GROUP BY se.id
                HAVING COUNT(wset.id) > 0
                ORDER BY ws.workout_date DESC, se.id DESC
            """, (exercise_name,)).fetchall()

        if not history:
            self.add_label("No logs for this exercise yet.", 13, GRAY, 55)
            return

        content = self.make_scroll()
        for session_exercise_id, workout_date, started, ended, set_count, volume, best_weight, first_set, last_set in history:
            start_value = started or first_set
            end_value = ended or last_set
            seconds = 0
            if start_value and end_value:
                seconds = max(0, int((
                    datetime.fromisoformat(end_value) -
                    datetime.fromisoformat(start_value)
                ).total_seconds()))
            score = (volume / seconds * 100) if seconds > 0 else None
            score_text = f"{score:,.1f}" if score is not None else "—"
            duration_text = f"{seconds}s"
            content.add_widget(self.row_name(
                f"{workout_date}\n{volume:,.1f} kg-reps  •  {set_count} sets  •  "
                f"Best: {best_weight:g} kg\nTime: {duration_text}  •  Score: {score_text}\n"
                f"Tap to edit this log",
                lambda x, sid=session_exercise_id: self.open_session_exercise(sid)
            ))

    def show_add_session_exercise(self, *args):
        session_id = self.current_session_id
        with self.database() as conn:
            existing = {row[0] for row in conn.execute(
                "SELECT exercise_id FROM session_exercises WHERE session_id=? AND exercise_id IS NOT NULL",
                (session_id,)
            ).fetchall()}
        available = [(eid, name) for eid, name in self.get_exercises() if eid not in existing]
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        scroll = ScrollView()
        items = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(5))
        items.bind(minimum_height=items.setter("height"))
        if not available:
            items.add_widget(self.list_label("No additional exercises available."))
        for exercise_id, name in available:
            items.add_widget(self.row_name(
                name, lambda x, eid=exercise_id: self.add_session_exercise(eid)
            ))
        scroll.add_widget(items)
        layout.add_widget(scroll)
        popup = self.open_popup("ADD EXERCISE", layout, 0.75)
        self.add_exercise_popup = popup

    def add_session_exercise(self, exercise_id):
        with self.database() as conn:
            name = conn.execute("SELECT name FROM exercises WHERE id=?", (exercise_id,)).fetchone()
            if not name:
                return
            position = conn.execute(
                "SELECT COALESCE(MAX(position), -1)+1 FROM session_exercises WHERE session_id=?",
                (self.current_session_id,)
            ).fetchone()[0]
            conn.execute("""                INSERT INTO session_exercises (session_id, exercise_id, exercise_name, position)
                VALUES (?, ?, ?, ?)
            """, (self.current_session_id, exercise_id, name[0], position))
        if hasattr(self, "add_exercise_popup"):
            self.add_exercise_popup.dismiss()
        self.open_session(self.current_session_id)

    def finish_workout(self, *args):
        with self.database() as conn:
            row = conn.execute(
                "SELECT id FROM workout_sessions WHERE id=? AND status='in_progress'",
                (self.current_session_id,)
            ).fetchone()
            if not row:
                return

            now = datetime.now().isoformat(timespec="seconds")
            # Use each exercise's final logged set as its end time.
            conn.execute("""
                UPDATE session_exercises
                SET ended_at=(
                    SELECT MAX(logged_at) FROM workout_sets
                    WHERE workout_sets.session_exercise_id=session_exercises.id
                )
                WHERE session_id=? AND ended_at IS NULL
                  AND EXISTS (
                    SELECT 1 FROM workout_sets
                    WHERE workout_sets.session_exercise_id=session_exercises.id
                  )
            """, (self.current_session_id,))
            conn.execute("""
                UPDATE workout_sessions
                SET ended_at=?, status='completed'
                WHERE id=?
            """, (now, self.current_session_id))

        self.open_session(self.current_session_id)

    # GENERAL UI

    def row_name(self, name, callback=None):
        label = Button(
            text=name,
            font_size=dp(14),
            color=WHITE,
            background_normal="",
            background_color=CARD,
            size_hint_y=None,
            height=dp(58),
            halign="left",
            valign="middle",
            padding=(dp(10), 0)
        )

        label.bind(size=label.setter("text_size"))

        if callback:
            label.bind(on_release=callback)
        else:
            label.disabled = True

        return label

    def small_button(self, text, callback, color=CARD):
        button = Button(
            text=text,
            size_hint_x=None,
            width=dp(48),
            background_normal="",
            background_color=color,
            color=WHITE,
            font_size=dp(12)
        )
        button.bind(on_release=callback)
        return button

    def list_label(self, text):
        return Label(
            text=text,
            color=GRAY,
            font_size=dp(14),
            size_hint_y=None,
            height=dp(100)
        )

    def make_popup_button(self, text, callback,
                          color=CARD, text_color=WHITE):
        button = Button(
            text=text,
            background_normal="",
            background_color=color,
            color=text_color
        )
        button.bind(on_release=callback)
        return button

    def confirm_action(self, title, message, action):
        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        layout.add_widget(
            Label(
                text=message,
                color=WHITE
            )
        )

        buttons = BoxLayout(
            size_hint_y=None,
            height=dp(50),
            spacing=dp(10)
        )

        popup = self.open_popup(title, layout, 0.32)

        def confirm(instance):
            action()
            popup.dismiss()

        buttons.add_widget(
            self.make_popup_button(
                "DELETE", confirm, RED
            )
        )

        buttons.add_widget(
            self.make_popup_button(
                "CANCEL", lambda x: popup.dismiss()
            )
        )

        layout.add_widget(buttons)

    def info_popup(self, title, message):
        layout = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        layout.add_widget(
            Label(text=message, color=WHITE)
        )

        popup = self.open_popup(title, layout, 0.3)

        layout.add_widget(
            self.make_popup_button(
                "OK", lambda x: popup.dismiss(), GREEN, BG
            )
        )

    # PLACEHOLDER PAGES

    def show_page(self, title):
        self.clear_screen()

        self.add_header(title, self.show_home)

        self.add_label(
            "This feature will be implemented in a later step.",
            14, GRAY, 80
        )

        self.root_layout.add_widget(Widget())


if __name__ == "__main__":
    IronLogApp().run()