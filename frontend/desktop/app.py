"""Tkinter directory GUI using the same FastAPI backend as the browser UI."""
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
from frontend.desktop.api_client import HealthScoutClient, ApiError, BackgroundTasks, bed_summary


class HealthScoutDesktop(ttk.Frame):
    def __init__(self, master, base_url="http://127.0.0.1:8000"):
        super().__init__(master, padding=22)
        self.pack(fill="both", expand=True)
        master.title("HealthScout | Hospital directory")
        master.geometry("1100x670")
        master.minsize(860, 550)
        self.tasks = BackgroundTasks()
        self.client = None
        self.rows = {}
        self.busy = False
        self.closed = False
        self.districts = {"All districts"}
        self.server = tk.StringVar(value=base_url)
        self.district = tk.StringVar(value="All districts")
        self.query = tk.StringVar()
        self.only_icu = tk.BooleanVar()
        self.status = tk.StringVar(value="Connect to the running HealthScout server.")
        self.selection_text = tk.StringVar(value="Select a hospital to see its contact and report time.")
        style = ttk.Style(master)
        style.configure("Title.TLabel", font=("Helvetica", 25, "bold"))
        style.configure("Treeview", rowheight=32)
        ttk.Label(self, text="HealthScout", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Hospital discovery and reported bed availability").pack(anchor="w", pady=(2, 8))
        ttk.Label(self, text="Educational demo: sample records. Confirm availability directly with the hospital.",
                  foreground="#8c4b00").pack(anchor="w", pady=(0, 18))
        connection = ttk.Frame(self)
        connection.pack(fill="x", pady=(0, 12))
        ttk.Label(connection, text="Server").pack(side="left")
        ttk.Entry(connection, textvariable=self.server, width=45).pack(side="left", padx=10)
        self.refresh_button = ttk.Button(connection, text="Connect / refresh", command=self.refresh)
        self.refresh_button.pack(side="left")
        ttk.Button(connection, text="Open web app", command=self.open_web).pack(side="right")
        filters = ttk.Frame(self)
        filters.pack(fill="x", pady=(0, 14))
        ttk.Label(filters, text="District").pack(side="left")
        self.district_box = ttk.Combobox(filters, textvariable=self.district, values=["All districts"], state="readonly", width=22)
        self.district_box.pack(side="left", padx=10)
        ttk.Entry(filters, textvariable=self.query, width=24).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(filters, text="Usable ICU available", variable=self.only_icu).pack(side="left")
        self.search_button = ttk.Button(filters, text="Search", command=self.refresh)
        self.search_button.pack(side="right")
        ttk.Label(self, text="Search accepts a hospital name or location. Counts show Unknown when the census is unusable.").pack(anchor="w", pady=(0, 8))
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        columns = ("hospital", "district", "icu", "general", "source")
        self.tree = ttk.Treeview(table, columns=columns, show="headings", selectmode="browse")
        for name, title, width in zip(columns, ("Hospital", "District", "ICU", "General", "Source"), (370, 170, 100, 100, 100)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, minwidth=65, stretch=True)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda event: self.open_selected())
        ttk.Label(self, textvariable=self.selection_text, wraplength=1000).pack(anchor="w", pady=(12, 8))
        actions = ttk.Frame(self)
        actions.pack(fill="x")
        ttk.Button(actions, text="View doctors / request appointment", command=self.open_selected).pack(side="left")
        ttk.Button(actions, text="Analytics in browser", command=lambda: self.open_web("/analytics")).pack(side="right")
        ttk.Label(self, textvariable=self.status, wraplength=1000).pack(anchor="w", pady=(14, 0))
        master.protocol("WM_DELETE_WINDOW", self.close)
        self.after(80, self.poll_results)
        self.after(100, self.refresh)

    def refresh(self):
        if self.busy:
            return
        try:
            client = HealthScoutClient(self.server.get())
        except ApiError as exc:
            self.status.set(str(exc))
            return
        # Capture widget values on the GUI thread before starting the worker.
        district, query, only_icu = self.district.get(), self.query.get(), self.only_icu.get()
        self.busy = True
        self.refresh_button.state(["disabled"])
        self.search_button.state(["disabled"])
        self.status.set("Loading hospital directory...")
        self.tasks.submit(lambda: (client, client.hospitals(district, query, only_icu)))

    def poll_results(self):
        if self.closed:
            return
        result = self.tasks.poll()
        if result is not None:
            self.busy = False
            self.refresh_button.state(["!disabled"])
            self.search_button.state(["!disabled"])
            success, payload = result
            if success:
                self.client, hospitals = payload
                self.render_hospitals(hospitals)
            else:
                # An old result must not look like a successful refresh.
                self.tree.delete(*self.tree.get_children())
                self.rows.clear()
                self.selection_text.set("No current results. Reconnect to try again.")
                self.status.set(str(payload) if isinstance(payload, ApiError) else "Unable to load hospitals. Please try again.")
        self.after(80, self.poll_results)

    def render_hospitals(self, hospitals):
        self.tree.delete(*self.tree.get_children())
        self.rows = {str(h["id"]): h for h in hospitals}
        for key, hospital in self.rows.items():
            icu, general, source = bed_summary(hospital)
            self.tree.insert("", "end", iid=key, values=(hospital["name"], hospital["district"], icu, general, source))
        self.districts.update(h["district"] for h in hospitals)
        self.district_box["values"] = ["All districts"] + sorted(self.districts - {"All districts"})
        self.selection_text.set("Select a hospital to see its contact and report time.")
        self.status.set(f"{len(hospitals)} hospital(s) loaded. Booking opens the protected web workflow and requires sign-in.")

    def on_select(self, event=None):
        selected = self.tree.selection()
        if selected:
            hospital = self.rows[selected[0]]
            bed = hospital.get("bed_status") or {}
            self.selection_text.set(f"Phone: {hospital['phone']}    Last reported: {bed.get('last_updated', 'Unknown')}\n{hospital.get('address', '')}")

    def open_selected(self):
        selected = self.tree.selection()
        if not selected or not self.client:
            self.status.set("Select a hospital first.")
            return
        webbrowser.open(self.client.hospital_url(self.rows[selected[0]]["id"]))

    def open_web(self, path="/"):
        try:
            client = HealthScoutClient(self.server.get())
            webbrowser.open(client.base_url + path)
        except ApiError as exc:
            messagebox.showerror("Server address", str(exc), parent=self)

    def close(self):
        self.closed = True
        self.tasks.close()
        self.master.destroy()


def main():
    import argparse
    parser = argparse.ArgumentParser(description="HealthScout Tkinter hospital directory")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise SystemExit("Tk could not open a window. Run python -m tkinter in a desktop terminal to check your Tk installation and display. " + str(exc)) from exc
    HealthScoutDesktop(root, args.server)
    root.mainloop()


if __name__ == "__main__":
    main()
