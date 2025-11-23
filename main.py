import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import sqlite3
import customtkinter as ctk
import json
import os, sys
from pymongo import MongoClient, mongo_client
import threading
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
import pandas as pd
from pathlib import Path
 
# --- Modern GUI Settings ---
try:
    import psycopg2
except ImportError:
    messagebox.showerror("Missing Dependency", "psycopg2 is not installed. Please run 'pip install psycopg2-binary' to use PostgreSQL.")
    sys.exit(1)
try:
    import pyodbc
    from sqlalchemy import create_engine
except ImportError:
    messagebox.showerror("Missing Dependency", "pyodbc or sqlalchemy is not installed. Please run 'pip install pyodbc sqlalchemy' to use MS SQL Server.")
    # We don't exit here, as the app can still run for other DBs

ctk.set_appearance_mode("System")  # "System", "Dark", "Light"
ctk.set_default_color_theme("blue") # "blue", "green", "dark-blue"
 
 
class SQLNoSQLConverterApp:
    """
    A Tkinter GUI application for converting data between SQLite (SQL)
    and MongoDB (NoSQL) databases.
    """

    def __init__(self, root):
        self.root = root
        self.root.title("SQL (SQLite) <-> NoSQL (MongoDB) Converter")
        self.root.geometry("850x750")
 
        self.root.grid_columnconfigure(0, weight=1)

        # --- Member variables ---
        self.sql_type = tk.StringVar(value="SQLite")
        
        # SQLite
        self.sqlite_path = tk.StringVar()
        
        # PostgreSQL
        self.pg_host = tk.StringVar(value="localhost")
        self.pg_port = tk.StringVar(value="5432")
        self.pg_dbname = tk.StringVar(value="postgres")
        self.pg_user = tk.StringVar(value="postgres")
        self.pg_password = tk.StringVar()
        self.pg_conn = None # To store active PG connection

        # MS SQL Server
        self.mssql_server = tk.StringVar(value="localhost")
        self.mssql_dbname = tk.StringVar(value="master")
        self.mssql_user = tk.StringVar()
        self.mssql_password = tk.StringVar()
        self.mssql_conn = None # To store active MS SQL connection

        # MongoDB
        self.mongo_uri = tk.StringVar(value="mongodb://localhost:27017/")
        self.mongo_db_name = tk.StringVar(value="converted_db")
        self.mongo_client = None
        self.use_custom_query = tk.BooleanVar(value=False)
        self.custom_collection_name = tk.StringVar()

        self.create_widgets()

    def create_widgets(self):
        """Create and layout all the GUI widgets."""

        # --- SQLite Frame ---
        sqlite_frame = ctk.CTkFrame(self.root)
        sqlite_frame.grid(row=0, column=0, padx=15, pady=10, sticky="ew")
        sqlite_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(sqlite_frame, text="SQL Source", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, columnspan=3, padx=10, pady=(10,5), sticky="w")
        
        ctk.CTkLabel(sqlite_frame, text="DB Type:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.combo_sql_type = ctk.CTkComboBox(sqlite_frame, variable=self.sql_type, values=["SQLite", "PostgreSQL", "SQL Server"], command=self._on_sql_type_change)
        self.combo_sql_type.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        # --- SQLite Widgets ---
        self.sqlite_widgets_frame = ctk.CTkFrame(sqlite_frame, fg_color="transparent")
        self.sqlite_widgets_frame.grid(row=2, column=0, columnspan=3, sticky="ew")
        self.sqlite_widgets_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.sqlite_widgets_frame, text="Database File:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        self.entry_sqlite_path = ctk.CTkEntry(self.sqlite_widgets_frame, textvariable=self.sqlite_path, state="disabled")
        self.entry_sqlite_path.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(self.sqlite_widgets_frame, text="Browse...", command=self.browse_sqlite_db).grid(row=0, column=2, padx=10, pady=5)

        # --- PostgreSQL Widgets ---
        self.postgres_widgets_frame = ctk.CTkFrame(sqlite_frame, fg_color="transparent")
        self.postgres_widgets_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.postgres_widgets_frame, text="Host:").grid(row=0, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.postgres_widgets_frame, textvariable=self.pg_host).grid(row=0, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.postgres_widgets_frame, text="Port:").grid(row=1, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.postgres_widgets_frame, textvariable=self.pg_port).grid(row=1, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.postgres_widgets_frame, text="DB Name:").grid(row=2, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.postgres_widgets_frame, textvariable=self.pg_dbname).grid(row=2, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.postgres_widgets_frame, text="User:").grid(row=3, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.postgres_widgets_frame, textvariable=self.pg_user).grid(row=3, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.postgres_widgets_frame, text="Password:").grid(row=4, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.postgres_widgets_frame, textvariable=self.pg_password, show="*").grid(row=4, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkButton(self.postgres_widgets_frame, text="Connect", command=self.connect_and_load_postgres_tables).grid(row=0, column=2, rowspan=5, padx=10, pady=5, ipady=40)

        # --- MS SQL Server Widgets ---
        self.mssql_widgets_frame = ctk.CTkFrame(sqlite_frame, fg_color="transparent")
        self.mssql_widgets_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.mssql_widgets_frame, text="Server:").grid(row=0, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.mssql_widgets_frame, textvariable=self.mssql_server).grid(row=0, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.mssql_widgets_frame, text="DB Name:").grid(row=1, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.mssql_widgets_frame, textvariable=self.mssql_dbname).grid(row=1, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.mssql_widgets_frame, text="User (optional):").grid(row=2, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.mssql_widgets_frame, textvariable=self.mssql_user).grid(row=2, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkLabel(self.mssql_widgets_frame, text="Password (optional):").grid(row=3, column=0, padx=10, pady=2, sticky="w")
        ctk.CTkEntry(self.mssql_widgets_frame, textvariable=self.mssql_password, show="*").grid(row=3, column=1, padx=5, pady=2, sticky="ew")
        ctk.CTkButton(self.mssql_widgets_frame, text="Connect", command=self.connect_and_load_mssql_tables).grid(row=0, column=2, rowspan=4, padx=10, pady=5, ipady=30)

        # --- Common SQL Widgets ---
        ctk.CTkLabel(sqlite_frame, text="Select Table:").grid(row=3, column=0, padx=10, pady=5, sticky="w")
        self.combo_sql_tables = ctk.CTkComboBox(sqlite_frame, state="readonly", values=[])
        self.combo_sql_tables.grid(row=3, column=1, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(sqlite_frame, text="Preview Data", command=self.preview_sql_data).grid(row=3, column=2, padx=10, pady=5)

        # --- Custom Query Section ---
        self.custom_query_checkbox = ctk.CTkCheckBox(
            sqlite_frame, text="Use Custom Query", variable=self.use_custom_query,
            command=self.toggle_custom_query_widgets
        )
        self.custom_query_checkbox.grid(row=4, column=0, columnspan=3, padx=10, pady=(10, 0), sticky="w")
        self.custom_query_frame = ctk.CTkFrame(sqlite_frame)
        self.custom_query_frame.grid(row=5, column=0, columnspan=3, padx=5, pady=5, sticky="ew")
        self.custom_query_frame.columnconfigure(1, weight=1)

        ctk.CTkLabel(self.custom_query_frame, text="SQL Query:").grid(row=0, column=0, padx=10, pady=5, sticky="nw")
        self.custom_query_text = ctk.CTkTextbox(self.custom_query_frame, wrap=tk.WORD, height=120)
        self.custom_query_text.grid(row=0, column=1, padx=10, pady=5, sticky="ew")

        ctk.CTkLabel(self.custom_query_frame, text="Target Collection Name:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.entry_custom_collection = ctk.CTkEntry(self.custom_query_frame, textvariable=self.custom_collection_name)
        self.entry_custom_collection.grid(row=1, column=1, padx=10, pady=5, sticky="ew")

        # --- MongoDB Frame ---
        mongo_frame = ctk.CTkFrame(self.root)
        mongo_frame.grid(row=1, column=0, padx=15, pady=10, sticky="ew")
        mongo_frame.columnconfigure(1, weight=1)
        ctk.CTkLabel(mongo_frame, text="NoSQL Destination/Source (MongoDB)", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, columnspan=3, padx=10, pady=(10,5), sticky="w")

        ctk.CTkLabel(mongo_frame, text="Connection URI:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.entry_mongo_uri = ctk.CTkEntry(mongo_frame, textvariable=self.mongo_uri)
        self.entry_mongo_uri.grid(row=1, column=1, padx=5, pady=5, sticky="ew")

        ctk.CTkLabel(mongo_frame, text="Database Name:").grid(row=2, column=0, padx=10, pady=5, sticky="w")
        self.entry_mongo_db = ctk.CTkEntry(mongo_frame, textvariable=self.mongo_db_name)
        self.entry_mongo_db.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        ctk.CTkButton(mongo_frame, text="Connect & Refresh Collections", command=self.connect_and_load_mongo).grid(row=1, column=2, rowspan=2, padx=10, pady=5, ipady=10)

        ctk.CTkLabel(mongo_frame, text="Select Collection:").grid(row=3, column=0, padx=10, pady=5, sticky="w")
        self.combo_mongo_collections = ctk.CTkComboBox(mongo_frame, state="readonly", values=[])
        self.combo_mongo_collections.grid(row=3, column=1, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(mongo_frame, text="Preview Data", command=self.preview_mongo_data).grid(row=3, column=2, padx=10, pady=5)

        # --- Conversion Buttons Frame ---
        conversion_frame = ctk.CTkFrame(self.root)
        conversion_frame.grid(row=3, column=0, padx=15, pady=10, sticky="ew")
        conversion_frame.grid_columnconfigure((0, 1), weight=1)
        self.btn_sql_to_mongo = ctk.CTkButton(conversion_frame, text="Convert SQL to MongoDB >>", command=self.convert_sql_to_mongo, height=40)
        self.btn_sql_to_mongo.grid(row=0, column=0, padx=5, pady=10, sticky="nsew")
        self.btn_mongo_to_sql = ctk.CTkButton(conversion_frame, text="<< Convert MongoDB to SQL", command=self.convert_mongo_to_sql)
        self.btn_mongo_to_sql.grid(row=0, column=1, padx=5, pady=10, sticky="ew")

        # --- Progress Bar ---
        self.progress_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        self.progress_bar = ctk.CTkProgressBar(self.progress_frame, orientation="horizontal", mode="determinate")
        self.progress_bar.set(0)

        # --- Log Area ---
        log_frame = ctk.CTkFrame(self.root) # Changed from row 4 to 5
        log_frame.grid(row=5, column=0, padx=15, pady=10, sticky="nsew")
        log_frame.grid_rowconfigure(1, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(5, weight=1) # Changed from 4 to 5
        ctk.CTkLabel(log_frame, text="Logs", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, padx=10, pady=(5,0), sticky="w")
        self.log_text = ctk.CTkTextbox(log_frame, wrap=tk.WORD, state="disabled")
        self.log_text.grid(row=1, column=0, padx=10, pady=(0,10), sticky="nsew")
        # --- Export Frame ---
        self.export_frame = ctk.CTkFrame(self.root)
        self.export_frame.grid(row=2, column=0, padx=15, pady=10, sticky="ew")
        self.export_frame.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(self.export_frame, text="Export to CSV", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, columnspan=2, padx=10, pady=(10,5), sticky="w")
        self.btn_export_sql_csv = ctk.CTkButton(self.export_frame, text="Export SQL Source to CSV", command=self.export_sql_to_csv)
        self.btn_export_sql_csv.grid(row=1, column=0, padx=5, pady=10, sticky="ew")
        self.btn_export_mongo_csv = ctk.CTkButton(self.export_frame, text="Export NoSQL Source to CSV", command=self.export_mongo_to_csv)
        self.btn_export_mongo_csv.grid(row=1, column=1, padx=5, pady=10, sticky="ew")

        self._on_sql_type_change() # Set initial UI state
        self.toggle_custom_query_widgets() # Set initial state

    def _on_sql_type_change(self, *args):
        """Shows/hides UI elements based on the selected SQL database type."""
        sql_type = self.sql_type.get()
        if sql_type == "SQLite":
            self.mssql_widgets_frame.grid_forget()
            self.postgres_widgets_frame.grid_forget()
            self.sqlite_widgets_frame.grid(row=2, column=0, columnspan=3, sticky="ew")
        elif sql_type == "PostgreSQL":
            self.mssql_widgets_frame.grid_forget()
            self.sqlite_widgets_frame.grid_forget()
            self.postgres_widgets_frame.grid(row=2, column=0, columnspan=3, sticky="ew")
        elif sql_type == "SQL Server":
            self.sqlite_widgets_frame.grid_forget()
            self.postgres_widgets_frame.grid_forget()
            self.mssql_widgets_frame.grid(row=2, column=0, columnspan=3, sticky="ew")

    def log(self, message):
        """Appends a message to the log text area."""
        def _log():
            self.log_text.configure(state="normal")
            self.log_text.insert(tk.END, message + "\n")
            self.log_text.configure(state="disabled")
            self.log_text.see(tk.END) # Auto-scroll
        # Ensure UI updates are done in the main thread
        self.root.after(0, _log)

    def browse_sqlite_db(self):
        """Opens a file dialog to select a SQLite DB and loads its tables."""
        path = filedialog.askopenfilename(
            title="Select SQLite Database File",
            filetypes=[("SQLite Databases", "*.db *.sqlite *.sqlite3"), ("All files", "*.*")]
        )
        if not path:
            return

        self.sqlite_path.set(path)
        self.log(f"Selected SQLite DB: {path}")
        try:
            conn = sqlite3.connect(path)
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [row[0] for row in cursor.fetchall()]
            conn.close()

            if tables:
                self.combo_sql_tables.configure(values=tables)
                self.combo_sql_tables.set(tables[0])
                self.log(f"Found tables: {', '.join(tables)}")
            else:
                self.combo_sql_tables.configure(values=[])
                self.combo_sql_tables.set("")
                self.log("No tables found in the selected database.")
        except Exception as e:
            messagebox.showerror("Error Reading DB", f"Failed to read tables from the database.\nError: {e}")
            self.log(f"ERROR: Could not read tables from {path}. Reason: {e}")

    def connect_and_load_postgres_tables(self):
        """Connects to PostgreSQL and loads schema tables."""
        try:
            self.log("Connecting to PostgreSQL...")
            conn = psycopg2.connect(
                host=self.pg_host.get(),
                port=self.pg_port.get(),
                dbname=self.pg_dbname.get(),
                user=self.pg_user.get(),
                password=self.pg_password.get()
            )
            self.pg_conn = conn # Store the connection
            self.log("✅ PostgreSQL connection successful.")
            
            cursor = conn.cursor()
            # Query to get tables from the public schema
            cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
            tables = [row[0] for row in cursor.fetchall()]
            cursor.close()

            if tables:
                self.combo_sql_tables.configure(values=tables)
                self.combo_sql_tables.set(tables[0])
                self.log(f"Found tables: {', '.join(tables)}")
            else:
                self.combo_sql_tables.configure(values=[])
                self.combo_sql_tables.set("")
                self.log("No tables found in the public schema.")

        except psycopg2.Error as e:
            self.pg_conn = None
            messagebox.showerror("PostgreSQL Connection Error", f"Could not connect to PostgreSQL.\nError: {e}")
            self.log(f"ERROR: PostgreSQL connection failed. Reason: {e}")

    def connect_and_load_mssql_tables(self):
        """Connects to MS SQL Server and loads schema tables."""
        try:
            self.log("Connecting to MS SQL Server...")
            server = self.mssql_server.get()
            dbname = self.mssql_dbname.get()
            user = self.mssql_user.get()
            password = self.mssql_password.get()

            # Find the best available ODBC driver
            drivers = [d for d in pyodbc.drivers() if d.startswith('ODBC Driver') and 'for SQL Server' in d]
            if not drivers:
                raise ConnectionError("No suitable MS SQL Server ODBC driver found. Please install it from Microsoft's website.")
            driver = drivers[-1] # Get the latest version
            self.log(f"Using ODBC Driver: {driver}")

            conn_str = f'DRIVER={{{driver}}};SERVER={server};DATABASE={dbname};TrustServerCertificate=yes;'
            if user:
                conn_str += f'UID={user};PWD={password};'
            else: # Use Windows Authentication
                conn_str += 'Trusted_Connection=yes;'

            conn = pyodbc.connect(conn_str)
            self.mssql_conn = conn
            self.log("✅ MS SQL Server connection successful.")

            cursor = conn.cursor()
            cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE'")
            tables = [row[0] for row in cursor.fetchall()]
            cursor.close()

            if tables:
                self.combo_sql_tables.configure(values=tables)
                self.combo_sql_tables.set(tables[0])
                self.log(f"Found tables: {', '.join(tables)}")
            else:
                self.combo_sql_tables.configure(values=[])
                self.combo_sql_tables.set("")
                self.log(f"No tables found in database '{dbname}'.")

        except (pyodbc.Error, ConnectionError) as e:
            self.mssql_conn = None
            messagebox.showerror("MS SQL Server Connection Error", f"Could not connect to SQL Server.\nError: {e}")
            self.log(f"ERROR: MS SQL Server connection failed. Reason: {e}")

    def connect_and_load_mongo(self):
        """Connects to MongoDB and loads the list of collections for the selected DB."""
        uri = self.mongo_uri.get()
        db_name = self.mongo_db_name.get()
        if not uri or not db_name:
            messagebox.showwarning("Input Required", "Please provide both MongoDB URI and Database Name.")
            return

        def _connect():
            self._toggle_buttons(False)
            try:
                self.log(f"Connecting to MongoDB at {uri}...")
                client = MongoClient(uri, serverSelectionTimeoutMS=5000)
                client.server_info()  # Force connection check
                self.mongo_client = client
                self.log("✅ MongoDB connection successful.")

                db = self.mongo_client[db_name]
                collections = db.list_collection_names()
                
                def _update_ui_success():
                    if collections:
                        self.combo_mongo_collections.configure(values=collections)
                        self.combo_mongo_collections.set(collections[0])
                        self.log(f"Found collections in '{db_name}': {', '.join(collections)}")
                    else:
                        self.combo_mongo_collections.configure(values=[])
                        self.combo_mongo_collections.set("")
                        self.log(f"No collections found in database '{db_name}'.")
                
                self.root.after(0, _update_ui_success)

            except (ConnectionFailure, ServerSelectionTimeoutError) as e:
                self.mongo_client = None
                self.root.after(0, lambda: messagebox.showerror("MongoDB Connection Error", f"Could not connect to MongoDB.\nError: {e}"))
                self.log(f"ERROR: MongoDB connection failed. Reason: {e}")
            except Exception as e:
                self.mongo_client = None
                self.root.after(0, lambda: messagebox.showerror("Error", f"An unexpected error occurred: {e}"))
                self.log(f"ERROR: An unexpected error occurred: {e}")
            finally:
                self.root.after(0, lambda: self._toggle_buttons(True))

        threading.Thread(target=_connect, daemon=True).start()


    def _show_preview_window(self, df, title):
        """Creates a Toplevel window to display a DataFrame in a Treeview."""
        if df.empty:
            messagebox.showinfo("Preview", "The selected table or collection is empty.")
            return

        preview_win = ctk.CTkToplevel(self.root)
        preview_win.title(title)
        preview_win.geometry("700x400")

        frame = ctk.CTkFrame(preview_win)
        frame.pack(padx=10, pady=10, fill="both", expand=True)

        cols = list(df.columns)
        tree = ttk.Treeview(frame, columns=cols, show="headings")

        for col in cols:
            tree.heading(col, text=col)
            tree.column(col, width=100, anchor="w")

        for index, row in df.iterrows():
            # Convert any non-string/numeric types to string for display
            values = [str(v) for v in row]
            tree.insert("", "end", values=values)

        # Scrollbars
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)

    def toggle_custom_query_widgets(self):
        """Enables or disables custom query widgets based on the checkbox state."""
        state = "normal" if self.use_custom_query.get() else "disabled"
        self.custom_query_text.configure(state=state)
        self.entry_custom_collection.configure(state=state)
        
        # Also disable/enable the table selector
        combo_state = "disabled" if self.use_custom_query.get() else "readonly"
        self.combo_sql_tables.configure(state=combo_state)

    def _quote_sql_identifier(self, identifier):
        """Quotes an SQL identifier correctly based on the selected DB type."""
        sql_type = self.sql_type.get()
        if sql_type == "PostgreSQL":
            return f'"{identifier}"'
        elif sql_type == "SQL Server":
            return f'[{identifier}]'
        else:  # SQLite and default
            return f'`{identifier}`'


    def preview_sql_data(self):
        """Shows a preview of the first 10 rows of the selected SQL table/query."""
        sql_type = self.sql_type.get()
        conn = None

        if sql_type == "SQLite":
            if not self.sqlite_path.get():
                messagebox.showwarning("Input Missing", "Please select a SQLite DB to preview.")
                return
        elif sql_type == "PostgreSQL":
            if not self.pg_conn or self.pg_conn.closed:
                messagebox.showwarning("Not Connected", "Please connect to PostgreSQL first.")
                return
        elif sql_type == "SQL Server":
            if not self.mssql_conn:
                messagebox.showwarning("Not Connected", "Please connect to SQL Server first.")
                return

        try:
            query = ""
            title_name = ""
            if self.use_custom_query.get():
                query = self.custom_query_text.get("1.0", tk.END).strip()
                if not query:
                    messagebox.showwarning("Input Missing", "Please enter a custom query to preview.")
                    return
                title_name = "Custom Query"
            else:
                table_name = self.combo_sql_tables.get()
                if not table_name:
                    messagebox.showwarning("Input Missing", "Please select a table to preview.")
                    return
                
                if sql_type == "SQL Server":
                    query = f"SELECT TOP 10 * FROM {self._quote_sql_identifier(table_name)}"
                else: # SQLite and PostgreSQL
                    query = f"SELECT * FROM {self._quote_sql_identifier(table_name)} LIMIT 10"
                title_name = table_name

            if sql_type == "SQLite":
                conn = sqlite3.connect(self.sqlite_path.get())
            elif sql_type == "PostgreSQL":
                conn = self.pg_conn
            else: # SQL Server
                conn = self.mssql_conn

            df = pd.read_sql(query, conn)
            if sql_type == "SQLite":
                conn.close()  # Close SQLite connection, keep PG connection open

            self._show_preview_window(df, f"Preview of '{title_name}'")
        except Exception as e:
            messagebox.showerror("Preview Error", f"Could not fetch data for preview.\nError: {e}")
            self.log(f"ERROR during SQL preview: {e}")

    def preview_mongo_data(self):
        """Shows a preview of the first 10 documents of the selected MongoDB collection."""
        collection_name = self.combo_mongo_collections.get()
        if not self.mongo_client:
            messagebox.showwarning("Not Connected", "Please connect to MongoDB first.")
            return
        if not collection_name:
            messagebox.showwarning("Input Missing", "Please select a MongoDB collection to preview.")
            return

        try:
            db = self.mongo_client[self.mongo_db_name.get()]
            cursor = db[collection_name].find().limit(10)
            # Normalize nested JSON for better preview
            df = pd.json_normalize(list(cursor))
            self._show_preview_window(df, f"Preview of '{collection_name}'")
        except Exception as e:
            messagebox.showerror("Preview Error", f"Could not fetch data for preview.\nError: {e}")
            self.log(f"ERROR during MongoDB preview: {e}")

    def _start_progress(self):
        """Shows and resets the progress bar."""
        self.progress_frame.grid(row=4, column=0, padx=15, pady=(0, 5), sticky="ew")
        self.progress_bar.set(0)

    def _update_progress(self, value):
        """Updates the progress bar's value."""
        self.progress_bar.set(value / 100)

    def _stop_progress(self):
        """Hides the progress bar."""
        self.progress_bar.set(0)
        self.progress_frame.grid_forget()


    def _toggle_buttons(self, enabled):
        """Enable or disable conversion buttons."""
        state = "normal" if enabled else "disabled" 
        self.btn_sql_to_mongo.configure(state=state)
        self.btn_mongo_to_sql.configure(state=state)
        self.btn_export_sql_csv.configure(state=state)
        self.btn_export_mongo_csv.configure(state=state)
        # Also toggle other interactive widgets to prevent changes during conversion
        self.entry_sqlite_path.configure(state="disabled" if not enabled else "normal")
        self.combo_sql_tables.configure(state="disabled" if not enabled else "readonly")
        self.entry_mongo_uri.configure(state="disabled" if not enabled else "normal")
        self.entry_mongo_db.configure(state="disabled" if not enabled else "normal")
        self.combo_mongo_collections.configure(state="disabled" if not enabled else "readonly")


    def _run_conversion_in_thread(self, target_func):
        """
        Runs the given conversion function in a separate thread to keep the UI responsive.
        """
        self._toggle_buttons(False)
        self.root.after(0, self._start_progress)
        thread = threading.Thread(target=target_func, daemon=True)
        thread.start()

    def convert_sql_to_mongo(self):
        """Starts the SQLite to MongoDB conversion in a new thread."""
        self._run_conversion_in_thread(self._worker_sql_to_mongo)

    def _worker_sql_to_mongo(self):
        """The actual worker for SQLite to MongoDB conversion."""
        sql_type = self.sql_type.get()
        use_custom = self.use_custom_query.get()
        conn = None

        if sql_type == "SQLite" and not self.sqlite_path.get():
            self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Please select a SQLite database file."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return # Added return here
        if sql_type == "PostgreSQL": # Changed from elif to if
            if not self.pg_conn or self.pg_conn.closed:
                self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to PostgreSQL first."))
                self.root.after(0, lambda: self._toggle_buttons(True))
                return # Added return here
        if sql_type == "SQL Server" and not self.mssql_conn: # Changed from elif to if
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to SQL Server first."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return

        if not self.mongo_client:
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to MongoDB first."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return

        db_name = self.mongo_db_name.get()
        
        try: # Main logic
            query = ""
            if use_custom:
                query = self.custom_query_text.get("1.0", tk.END).strip()
                collection_name = self.custom_collection_name.get().strip()
                if not query or not collection_name:
                    self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Custom query and target collection name are required."))
                    raise ValueError("Custom query or collection name missing.")
            else:
                table_name = self.combo_sql_tables.get()
                if not table_name:
                    self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Please select a table to convert."))
                    raise ValueError("Table name missing.")
                query = f"SELECT * FROM {self._quote_sql_identifier(table_name)}"
                collection_name = table_name

            self.log(f"Starting conversion: {sql_type} to MongoDB collection '{collection_name}'...")

            # 1. Read data from SQLite
            self.root.after(0, lambda: self._update_progress(25))
            if sql_type == "SQLite":
                conn = sqlite3.connect(self.sqlite_path.get())
            elif sql_type == "PostgreSQL":
                conn = self.pg_conn
            else: # SQL Server
                conn = self.mssql_conn

            df = pd.read_sql(query, conn)
            if sql_type == "SQLite": # Only close SQLite connection, others are persistent
                conn.close()
            self.log(f"Read {len(df)} rows from {sql_type}.")

            # 2. Convert DataFrame to list of dictionaries (records)
            self.root.after(0, lambda: self._update_progress(50))
            data_to_insert = df.to_dict(orient='records')

            if not data_to_insert:
                self.log("Warning: Source is empty. Nothing to convert.")
                self.root.after(0, lambda: messagebox.showinfo("Complete", "The source table/query is empty. No data was converted."))
                return

            # 3. Insert data into MongoDB
            db = self.mongo_client[db_name]
            collection = db[collection_name]

            # Ask for overwrite confirmation in the main thread
            overwrite = False
            if collection_name in db.list_collection_names():
                # Use a blocking mechanism to get user input from the main thread
                confirm_event = threading.Event()
                user_choice = tk.BooleanVar()
                def ask():
                    user_choice.set(messagebox.askyesno("Confirm Overwrite", f"Collection '{collection_name}' already exists. Overwrite it?"))
                    confirm_event.set()
                self.root.after(0, ask)
                confirm_event.wait() # Wait for the user to click yes/no
                overwrite = user_choice.get()

                if overwrite:
                    collection.drop()
                    self.log(f"Dropped existing collection '{collection_name}'.")
                else:
                    self.log("Conversion cancelled by user.")
                    return

            self.root.after(0, lambda: self._update_progress(75))
            result = collection.insert_many(data_to_insert)
            self.log(f"Successfully inserted {len(result.inserted_ids)} documents into '{collection_name}'.")
            self.root.after(0, lambda: messagebox.showinfo("Success", f"Successfully converted {len(df)} records to MongoDB collection '{collection_name}'."))

            # Refresh collections list
            self.root.after(0, lambda: self._update_progress(100))
            self.root.after(0, self.connect_and_load_mongo)

        except Exception as e: # Error handling
            self.root.after(0, lambda: messagebox.showerror("Conversion Error", f"An error occurred during conversion: {e}"))
            self.log(f"ERROR during SQL to NoSQL conversion: {e}")
        finally: # Always re-enable buttons
            self.root.after(0, self._stop_progress)
            self.root.after(0, lambda: self._toggle_buttons(True))
            
    def convert_mongo_to_sql(self):
        """Starts the MongoDB to SQLite conversion in a new thread."""
        self._run_conversion_in_thread(self._worker_mongo_to_sql)

    def _worker_mongo_to_sql(self):
        """The actual worker for MongoDB to SQLite conversion."""
        sql_type = self.sql_type.get()
        collection_name = self.combo_mongo_collections.get()
        db_name = self.mongo_db_name.get()

        if not collection_name:
            self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Please select a MongoDB collection."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return # Added return here
        
        if sql_type == "PostgreSQL" and (not self.pg_conn or self.pg_conn.closed): # Changed from elif to if
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to PostgreSQL to use it as a destination."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return # Added return here
        if sql_type == "SQL Server" and not self.mssql_conn: # Changed from elif to if
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to SQL Server to use it as a destination."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return

        if not self.mongo_client:
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to MongoDB first."))
            self.root.after(0, lambda: self._toggle_buttons(True))
            return

        # Define output SQLite DB path
        output_db_path = None
        if sql_type == "SQLite":
            output_db_path = Path(f"{collection_name}_from_mongo.db")
            if output_db_path.exists():
                confirm_event = threading.Event()
                user_choice = tk.BooleanVar()
                def ask():
                    user_choice.set(messagebox.askyesno("Confirm Overwrite", f"Database file '{output_db_path}' already exists. Overwrite it?"))
                    confirm_event.set()
                self.root.after(0, ask)
                confirm_event.wait()
                if not user_choice.get():
                    self.log("Conversion cancelled by user.")
                    self.root.after(0, self._stop_progress)
                    self.root.after(0, lambda: self._toggle_buttons(True))
                    return

        try: # Main logic
            self.log(f"Starting conversion: MongoDB collection '{collection_name}' to {sql_type} table...")

            # 1. Read data from MongoDB
            self.root.after(0, lambda: self._update_progress(25))
            db = self.mongo_client[db_name]
            collection = db[collection_name]
            cursor = collection.find()
            data = list(cursor)

            if not data:
                self.log("Warning: Collection is empty. Nothing to convert.")
                self.root.after(0, lambda: messagebox.showinfo("Complete", "The MongoDB collection is empty. No data was converted."))
                return

            self.log(f"Read {len(data)} documents from collection '{collection_name}'.")

            # 2. Convert to Pandas DataFrame using json_normalize for nested data
            self.root.after(0, lambda: self._update_progress(50))
            df = pd.json_normalize(data, sep='_')

            if '_id' in df.columns:
                df['_id'] = df['_id'].astype(str) # Convert ObjectId to string
                self.log("Converted MongoDB '_id' field to string.")

            # Sanitize column names for SQL (e.g., remove spaces, special chars)
            sanitized_columns = {col: ''.join(e for e in col if e.isalnum() or e == '_') for col in df.columns}
            df.rename(columns=sanitized_columns, inplace=True)
            self.log(f"Sanitized column names for SQL compatibility.")

            # Convert any remaining complex types (list) to JSON strings
            self.root.after(0, lambda: self._update_progress(75))
            for col in df.columns:
                if df[col].apply(lambda x: isinstance(x, list)).any():
                    self.log(f"Converting list data in column '{col}' to JSON strings.")
                    df[col] = df[col].apply(lambda x: json.dumps(x) if isinstance(x, list) else x)

            # 3. Write data to SQLite
            self.root.after(0, lambda: self._update_progress(90))
            # Use the collection name as the table name, ensuring it's a valid SQL identifier
            table_name_sql = ''.join(e for e in collection_name if e.isalnum() or e == '_')

            if sql_type == "SQLite":
                conn = sqlite3.connect(output_db_path)
                df.to_sql(table_name_sql, conn, if_exists='replace', index=False)
                conn.close()
                self.log(f"Successfully wrote {len(df)} rows to table '{table_name_sql}' in '{output_db_path}'.")
                self.root.after(0, lambda: messagebox.showinfo("Success", f"Successfully converted {len(df)} records to SQLite table '{table_name_sql}' in the file:\n{output_db_path.resolve()}"))

                # Ask to open the folder containing the new DB
                self.root.after(0, lambda: self._update_progress(100))
                
                confirm_event_open = threading.Event()
                open_choice = tk.BooleanVar()
                def ask_open():
                    open_choice.set(messagebox.askyesno("Open Folder", "Do you want to open the folder containing the new database file?"))
                    confirm_event_open.set()
                self.root.after(0, ask_open)
                confirm_event_open.wait()
                if open_choice.get():
                    self.root.after(0, lambda: os.startfile(output_db_path.parent))
            
            else: # PostgreSQL or SQL Server
                if sql_type == "PostgreSQL":
                    uri = f"postgresql+psycopg2://{self.pg_user.get()}:{self.pg_password.get()}@{self.pg_host.get()}:{self.pg_port.get()}/{self.pg_dbname.get()}"
                else: # SQL Server
                    server = self.mssql_server.get()
                    dbname = self.mssql_dbname.get()
                    # URL-encode the driver name to handle spaces
                    driver_name = "ODBC Driver 17 for SQL Server".replace(' ', '+')
                    # Add TrustServerCertificate=yes to the connection arguments
                    uri = f"mssql+pyodbc://{server}/{dbname}?driver={driver_name}&TrustServerCertificate=yes"
                engine = create_engine(uri)
                df.to_sql(table_name_sql, engine, if_exists='replace', index=False)
                self.log(f"Successfully wrote {len(df)} rows to {sql_type} table '{table_name_sql}'.")
                self.root.after(0, lambda: messagebox.showinfo("Success", f"Successfully converted {len(df)} records to {sql_type} table '{table_name_sql}'."))
                self.root.after(0, self.connect_and_load_postgres_tables) # Refresh table list

        except Exception as e: # Error handling
            self.root.after(0, lambda: messagebox.showerror("Conversion Error", f"An error occurred during conversion: {e}"))
            self.log(f"ERROR during NoSQL to SQL conversion: {e}")
        finally: # Always re-enable buttons
            self.root.after(0, self._stop_progress)
            self.root.after(0, lambda: self._toggle_buttons(True))
            
    def export_sql_to_csv(self):
        """Starts the SQL to CSV export in a new thread."""
        self._run_conversion_in_thread(self._worker_export_sql_to_csv)

    def _worker_export_sql_to_csv(self):
        """The actual worker for exporting SQL data to a CSV file."""
        sql_type = self.sql_type.get()
        use_custom = self.use_custom_query.get()
        conn = None

        # --- Input Validation ---
        if sql_type == "SQLite" and not self.sqlite_path.get():
            self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Please select a SQLite database file."))
            return # Added return here
        if sql_type == "PostgreSQL" and (not self.pg_conn or self.pg_conn.closed): # Changed from elif to if
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to PostgreSQL first."))
            return # Added return here
        if sql_type == "SQL Server" and not self.mssql_conn: # Changed from elif to if
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to SQL Server first."))
            return

        try:
            # --- Get Query ---
            query = ""
            source_name = ""
            if use_custom:
                query = self.custom_query_text.get("1.0", tk.END).strip()
                if not query:
                    raise ValueError("Custom query is empty.")
                source_name = "custom_query"
            else:
                table_name = self.combo_sql_tables.get()
                if not table_name:
                    raise ValueError("No table selected.")
                query = f"SELECT * FROM {self._quote_sql_identifier(table_name)}"
                source_name = table_name

            # --- Ask for output file path ---
            confirm_event = threading.Event()
            file_path_var = tk.StringVar()
            def ask_path():
                path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")], initialfile=f"{source_name}.csv")
                file_path_var.set(path)
                confirm_event.set()
            self.root.after(0, ask_path)
            confirm_event.wait()
            output_csv_path = file_path_var.get()

            if not output_csv_path:
                self.log("Export cancelled by user.")
                return

            self.log(f"Starting export: {sql_type} source to {output_csv_path}...")
            self.root.after(0, lambda: self._update_progress(25))

            # --- Read Data ---
            if sql_type == "SQLite":
                conn = sqlite3.connect(self.sqlite_path.get())
            elif sql_type == "PostgreSQL":
                conn = self.pg_conn
            else: # SQL Server
                conn = self.mssql_conn
            df = pd.read_sql(query, conn)
            if sql_type == "SQLite":
                conn.close()
            self.log(f"Read {len(df)} rows from {sql_type}.")
            self.root.after(0, lambda: self._update_progress(60))

            # --- Write to CSV ---
            df.to_csv(output_csv_path, index=False, encoding='utf-8-sig')
            self.log(f"✅ Successfully exported {len(df)} rows to {output_csv_path}.")
            self.root.after(0, lambda: self._update_progress(100))
            self.root.after(0, lambda: messagebox.showinfo("Success", f"Data successfully exported to:\n{output_csv_path}"))

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Export Error", f"An error occurred during export: {e}"))
            self.log(f"ERROR during SQL to CSV export: {e}")


        # --- Finalization ---
        self.root.after(0, self._stop_progress)
        self.root.after(0, lambda: self._toggle_buttons(True))

    def export_mongo_to_csv(self):
        """Starts the MongoDB to CSV export in a new thread."""
        # This is very similar to the beginning of _worker_mongo_to_sql
        # We can reuse the same logic for fetching and normalizing data
        # The only difference is the final output step.
        # For simplicity, we'll create a dedicated worker.
        self._run_conversion_in_thread(self._worker_export_mongo_to_csv)

    def _worker_export_mongo_to_csv(self):
        """The actual worker for exporting MongoDB data to a CSV file."""
        collection_name = self.combo_mongo_collections.get()
        db_name = self.mongo_db_name.get()

        # --- Input Validation ---
        if not self.mongo_client:
            self.root.after(0, lambda: messagebox.showwarning("Not Connected", "Please connect to MongoDB first."))
        elif not collection_name:
            self.root.after(0, lambda: messagebox.showwarning("Input Missing", "Please select a MongoDB collection to export."))
        else:
            try:
                # --- Ask for output file path in main thread ---
                confirm_event = threading.Event()
                file_path_var = tk.StringVar()
                def ask_path():
                    path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")], initialfile=f"{collection_name}.csv")
                    file_path_var.set(path)
                    confirm_event.set()
                self.root.after(0, ask_path)
                confirm_event.wait()
                output_csv_path = file_path_var.get()

                if not output_csv_path:
                    self.log("Export cancelled by user.")
                    return

                self.log(f"Starting export: MongoDB collection '{collection_name}' to {output_csv_path}...")
                self.root.after(0, lambda: self._update_progress(25))

                # --- Read Data from MongoDB ---
                db = self.mongo_client[db_name]
                cursor = db[collection_name].find()
                data = list(cursor)

                if not data:
                    self.log("Warning: Collection is empty. Nothing to export.")
                    self.root.after(0, lambda: messagebox.showinfo("Complete", "The MongoDB collection is empty. No data was exported."))
                    return

                self.log(f"Read {len(data)} documents from collection '{collection_name}'.")
                self.root.after(0, lambda: self._update_progress(50))

                # --- Normalize data and write to CSV ---
                df = pd.json_normalize(data, sep='_')
                if '_id' in df.columns:
                    df['_id'] = df['_id'].astype(str) # Convert ObjectId to string

                for col in df.columns:
                    if df[col].apply(lambda x: isinstance(x, list)).any():
                        df[col] = df[col].apply(lambda x: json.dumps(x) if isinstance(x, list) else x)
                
                self.root.after(0, lambda: self._update_progress(75))
                df.to_csv(output_csv_path, index=False, encoding='utf-8-sig')
                self.log(f"✅ Successfully exported {len(df)} rows to {output_csv_path}.")
                self.root.after(0, lambda: self._update_progress(100))
                self.root.after(0, lambda: messagebox.showinfo("Success", f"Data successfully exported to:\n{output_csv_path}"))

            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Export Error", f"An error occurred during export: {e}"))
                self.log(f"ERROR during MongoDB to CSV export: {e}")

        # --- Finalization ---
        self.root.after(0, self._stop_progress)
        self.root.after(0, lambda: self._toggle_buttons(True))


if __name__ == "__main__":
    app_root = ctk.CTk()
    app = SQLNoSQLConverterApp(app_root)
    app_root.mainloop()
