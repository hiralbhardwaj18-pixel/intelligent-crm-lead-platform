
import streamlit as st
import pandas as pd
import sqlite3

# ------------------------------------------------
# PAGE CONFIGURATION
# ------------------------------------------------

st.set_page_config(
    page_title="Intelligent CRM Platform",
    page_icon="📊",
    layout="wide"
)

# ------------------------------------------------
# DATABASE CONNECTION
# ------------------------------------------------

conn = sqlite3.connect("crm_database.db")
cursor = conn.cursor()

# Create leads table
cursor.execute("""
CREATE TABLE IF NOT EXISTS leads (
    lead_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT NOT NULL,
    mobile TEXT NOT NULL,
    email TEXT,
    city TEXT,
    source TEXT,
    status TEXT DEFAULT 'New',
    assigned_to TEXT
)
""")

# Add assigned_to column if database already exists
columns = [
    row[1]
    for row in cursor.execute(
        "PRAGMA table_info(leads)"
    ).fetchall()
]

if "assigned_to" not in columns:
    cursor.execute(
        "ALTER TABLE leads ADD COLUMN assigned_to TEXT"
    )

# Create ownership history table
cursor.execute("""
CREATE TABLE IF NOT EXISTS lead_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    action TEXT,
    assigned_to TEXT,
    changed_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

# Create dispute management table
cursor.execute("""
CREATE TABLE IF NOT EXISTS disputes (
    dispute_id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    reason TEXT,
    status TEXT DEFAULT 'Open',
    resolution TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()


# ------------------------------------------------
# USER LOGIN AND AUTHENTICATION
# ------------------------------------------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:

    st.title("CRM Admin Login")
    st.write("Please log in to access the CRM platform.")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input(
            "Password",
            type="password"
        )

        login_button = st.form_submit_button("Login")

        if login_button:
            if username == "admin" and password == "CRM@12345":
                st.session_state.logged_in = True
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid username or password.")

    st.stop()

with st.sidebar:
    st.success("Logged in as Admin")

    if st.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()


# ------------------------------------------------
# DASHBOARD
# ------------------------------------------------

st.title("Intelligent CRM-Based Lead Allocation")
st.subheader("Sales Operations Dashboard")

leads = pd.read_sql_query(
    "SELECT * FROM leads",
    conn
)

total = len(leads)
new = len(leads[leads["status"] == "New"])
assigned = len(leads[leads["status"] == "Assigned"])
pending = len(leads[leads["status"] == "Pending"])

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Leads", total)
col2.metric("New Leads", new)
col3.metric("Assigned Leads", assigned)
col4.metric("Pending Leads", pending)

st.divider()

# ------------------------------------------------
# 1. LEAD REGISTRATION
# ------------------------------------------------

st.header("1. Register New Lead")

with st.form("lead_form"):

    name = st.text_input("Customer Name")
    mobile = st.text_input("Mobile Number")
    email = st.text_input("Email Address")
    city = st.text_input("City")

    source = st.selectbox(
        "Lead Source",
        [
            "Website",
            "Facebook",
            "Referral",
            "Walk-in",
            "Other"
        ]
    )

    submitted = st.form_submit_button("Save Lead")

    if submitted:

        if not name.strip() or not mobile.strip():

            st.error(
                "Customer name and mobile number are required."
            )

        else:

            # Check duplicate mobile or email
            cursor.execute("""
                SELECT lead_id, customer_name
                FROM leads
                WHERE mobile = ?
                OR (
                    ? != ''
                    AND LOWER(email) = LOWER(?)
                )
            """, (
                mobile.strip(),
                email.strip(),
                email.strip()
            ))

            duplicate = cursor.fetchone()

            if duplicate:

                st.warning(
                    f"This customer may already exist. "
                    f"Existing Lead ID: {duplicate[0]}"
                )

            else:

                cursor.execute("""
                    INSERT INTO leads
                    (
                        customer_name,
                        mobile,
                        email,
                        city,
                        source
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    name.strip(),
                    mobile.strip(),
                    email.strip(),
                    city.strip(),
                    source
                ))

                conn.commit()

                st.success(
                    "Lead registered successfully!"
                )

                st.rerun()

st.divider()

# ------------------------------------------------
# 2. AUTOMATIC LEAD ALLOCATION
# ------------------------------------------------

st.header("2. Allocate Leads to Sales Executives")

executives = [
    "Rahul",
    "Priya",
    "Amit",
    "Neha"
]

unassigned = pd.read_sql_query("""
    SELECT lead_id, customer_name
    FROM leads
    WHERE status = 'New'
""", conn)

if not unassigned.empty:

    lead_options = {
        int(row["lead_id"]):
        f'{row["customer_name"]} (Lead ID: {row["lead_id"]})'
        for _, row in unassigned.iterrows()
    }

    with st.form("allocation_form"):

        selected_lead = st.selectbox(
            "Select New Lead",
            list(lead_options.keys()),
            format_func=lambda x: lead_options[x]
        )

        selected_executive = st.selectbox(
            "Select Sales Executive",
            executives
        )

        allocate = st.form_submit_button(
            "Allocate Lead"
        )

        if allocate:

            cursor.execute("""
                UPDATE leads
                SET status = 'Assigned',
                    assigned_to = ?
                WHERE lead_id = ?
                AND status = 'New'
            """, (
                selected_executive,
                selected_lead
            ))

            if cursor.rowcount == 1:

                cursor.execute("""
                    INSERT INTO lead_history
                    (lead_id, action, assigned_to)
                    VALUES (?, ?, ?)
                """, (
                    selected_lead,
                    "Lead Assigned",
                    selected_executive
                ))

                conn.commit()

                st.success(
                    "Lead allocated successfully!"
                )

                st.rerun()

            else:

                st.warning(
                    "This lead is no longer available."
                )

else:

    st.info(
        "There are no new leads available for allocation."
    )

st.divider()

# ------------------------------------------------
# 3. ALL LEAD RECORDS
# ------------------------------------------------

st.header("3. All Lead Records")

all_leads = pd.read_sql_query("""
    SELECT *
    FROM leads
    ORDER BY lead_id DESC
""", conn)

if not all_leads.empty:

    st.dataframe(
        all_leads,
        use_container_width=True
    )

else:

    st.info("No lead records available.")

st.divider()

# ------------------------------------------------
# 4. LEAD OWNERSHIP HISTORY
# ------------------------------------------------

st.header("4. Lead Ownership History")

history = pd.read_sql_query("""
    SELECT
        lead_id,
        action,
        assigned_to,
        changed_at
    FROM lead_history
    ORDER BY history_id DESC
""", conn)

if not history.empty:

    st.dataframe(
        history,
        use_container_width=True
    )

else:

    st.info(
        "No allocation history available yet."
    )

# ------------------------------------------------
# CLOSE DATABASE
# ------------------------------------------------


# ------------------------------------------------
# 5. MIS REPORTING MODULE
# ------------------------------------------------

st.divider()

st.header("5. MIS Reports")

# Lead status report
st.subheader("Lead Status Report")

status_report = pd.read_sql_query("""
    SELECT status, COUNT(*) AS total_leads
    FROM leads
    GROUP BY status
""", conn)

if not status_report.empty:
    st.bar_chart(
        status_report.set_index("status")
    )

# Executive-wise report
st.subheader("Sales Executive Performance")

executive_report = pd.read_sql_query("""
    SELECT assigned_to,
           COUNT(*) AS total_leads
    FROM leads
    WHERE assigned_to IS NOT NULL
    GROUP BY assigned_to
""", conn)

if not executive_report.empty:
    st.dataframe(
        executive_report,
        use_container_width=True
    )
    st.bar_chart(
        executive_report.set_index("assigned_to")
    )
else:
    st.info("No executive allocation data available.")

# Source-wise report
st.subheader("Lead Source Analysis")

source_report = pd.read_sql_query("""
    SELECT source,
           COUNT(*) AS total_leads
    FROM leads
    GROUP BY source
""", conn)

if not source_report.empty:
    st.dataframe(
        source_report,
        use_container_width=True
    )
    st.bar_chart(
        source_report.set_index("source")
    )

# Excel download
st.subheader("Download MIS Report")

excel_data = leads.to_csv(index=False).encode("utf-8")

st.download_button(
    label="Download Lead Report (CSV)",
    data=excel_data,
    file_name="CRM_Lead_Report.csv",
    mime="text/csv"
)

# ------------------------------------------------
# 6. DISPUTE MANAGEMENT MODULE
# ------------------------------------------------

st.divider()

st.header("6. Lead Dispute Management")

st.subheader("Register New Dispute")

dispute_leads = pd.read_sql_query("""
    SELECT lead_id, customer_name
    FROM leads
    ORDER BY lead_id
""", conn)

if not dispute_leads.empty:

    dispute_options = {
        int(row["lead_id"]):
        f'{row["customer_name"]} (Lead ID: {row["lead_id"]})'
        for _, row in dispute_leads.iterrows()
    }

    with st.form("dispute_form"):

        selected_id = st.selectbox(
            "Select Lead",
            list(dispute_options.keys()),
            format_func=lambda x: dispute_options[x]
        )

        reason = st.text_area(
            "Dispute Reason"
        )

        submitted_dispute = st.form_submit_button(
            "Register Dispute"
        )

        if submitted_dispute:

            if not reason.strip():
                st.error("Please enter the dispute reason.")

            else:
                cursor.execute("""
                    INSERT INTO disputes
                    (lead_id, reason)
                    VALUES (?, ?)
                """, (
                    selected_id,
                    reason.strip()
                ))

                conn.commit()

                st.success(
                    "Dispute registered successfully!"
                )

                st.rerun()

else:
    st.info("Register a lead before creating a dispute.")

st.divider()

st.subheader("Manage Disputes")

disputes = pd.read_sql_query("""
    SELECT * FROM disputes
    ORDER BY dispute_id DESC
""", conn)

if not disputes.empty:

    st.dataframe(
        disputes,
        use_container_width=True
    )

    dispute_ids = disputes["dispute_id"].tolist()

    selected_dispute = st.selectbox(
        "Select Dispute to Update",
        dispute_ids
    )

    with st.form("update_dispute_form"):

        new_status = st.selectbox(
            "Dispute Status",
            ["Open", "Under Review", "Resolved"]
        )

        resolution = st.text_area(
            "Resolution Details"
        )

        update_dispute = st.form_submit_button(
            "Update Dispute"
        )

        if update_dispute:

            cursor.execute("""
                UPDATE disputes
                SET status = ?, resolution = ?
                WHERE dispute_id = ?
            """, (
                new_status,
                resolution.strip(),
                selected_dispute
            ))

            conn.commit()

            st.success("Dispute updated successfully!")
            st.rerun()

else:
    st.info("No disputes registered yet.")

# Close database
conn.close()

