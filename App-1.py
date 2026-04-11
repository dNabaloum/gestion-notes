import streamlit as st
import sqlite3
import pandas as pd
import os
from io import BytesIO

# --- CONFIGURATION ---
st.set_page_config(page_title="Gestion Scolaire Expert", layout="wide")

# Connexion à la base de données (déplacé en haut pour être accessible partout)
conn = sqlite3.connect('gestion_universitaire.db', check_same_thread=False)
c = conn.cursor()

def init_db():
    c.execute('CREATE TABLE IF NOT EXISTS eleves (id INTEGER PRIMARY KEY, nom TEXT, prenom TEXT, universite TEXT, classe TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS sujets (id INTEGER PRIMARY KEY, titre TEXT, matiere TEXT, universite TEXT, fichier_path TEXT)')
    c.execute('''CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY, eleve_id INTEGER, titre_note TEXT, note REAL,
                    FOREIGN KEY(eleve_id) REFERENCES eleves(id))''')
    conn.commit()

init_db()

# --- 1. SYSTÈME DE SÉCURITÉ ---
def check_password():
    if "password_correct" not in st.session_state:
        st.session_state.password_correct = False
    if st.session_state.password_correct:
        return True

    st.markdown("### 🔒 Accès réservé à l'administration")
    password = st.text_input("Entrez le code d'accès pour déverrouiller", type="password")
    if st.button("Valider le code"):
        if password == "2026": 
            st.session_state.password_correct = True
            st.rerun()
        else:
            st.error("Code incorrect.")
    return False

# --- 2. GESTION DE LA NAVIGATION ---
if "page" not in st.session_state:
    st.session_state.page = "Accueil"

with st.sidebar:
    st.title("🚀 Menu Principal")
    if st.button("🏠 Page d'Accueil"):
        st.session_state.page = "Accueil"
    if st.button("📊 Espace de Gestion"):
        st.session_state.page = "Gestion"
    
    if st.session_state.get("password_correct"):
        st.write("---")
        if st.button("🚪 Se déconnecter"):
            st.session_state.password_correct = False
            st.session_state.page = "Accueil"
            st.rerun()

# --- 3. AFFICHAGE DE LA PAGE D'ACCUEIL ---
if st.session_state.page == "Accueil":
    st.title("🌟 Bienvenue dans votre Application de Gestion Scolaire")
    st.markdown("""
    ### Plateforme de centralisation des données académiques
    Cette application permet de piloter les résultats et les documents pour les établissements partenaires.
    
    **Vos outils :**
    * **Gestion des universités** : Aube Nouvelle, UCAO, ISFP.
    * **Suivi des notes** : Saisie par classe et exportation Excel.
    * **Archives** : Stockage de tous vos documents.
    
    ---
    *Propulsé par **Line Analytics**.*
    """)
    if st.button("Entrer dans l'espace de travail ➡️"):
        st.session_state.page = "Gestion"
        st.rerun()

# --- 4. ESPACE DE GESTION (SÉCURISÉ) ---
elif st.session_state.page == "Gestion":
    if check_password():
        # TOUT LE CODE CI-DESSOUS EST MAINTENANT PROTÉGÉ ET CACHÉ DE L'ACCUEIL
        st.sidebar.title("🏫 Navigation")
        univ_choisie = st.sidebar.selectbox("Choisir l'Université", ["Aube Nouvelle", "UCAO", "ISFP"])
        menu = st.sidebar.radio("Options", ["Tableau de bord", "Saisie des Notes", "Importer Élèves (Excel)", "Gérer les Sujets", "Suppression"])

        st.title(f"🎓 {univ_choisie}")

        # SECTION 1 : TABLEAU DE BORD
        if menu == "Tableau de bord":
            st.subheader(f"📊 Dashboard - {univ_choisie}")
            classe_view = st.selectbox("Filtrer par classe", ["Toutes", "L1", "L2", "L3", "M1", "M2"])
            query = '''SELECT eleves.nom, eleves.prenom, eleves.classe, notes.titre_note, notes.note 
                       FROM notes JOIN eleves ON notes.eleve_id = eleves.id 
                       WHERE eleves.universite = ?'''
            params = [univ_choisie]
            if classe_view != "Toutes":
                query += " AND eleves.classe = ?"
                params.append(classe_view)
            
            df = pd.read_sql(query, conn, params=params)
            if not df.empty:
                st.dataframe(df, use_container_width=True)
                st.write("---")
                try:
                    buffer = BytesIO()
                    with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                        df.to_excel(writer, index=False, sheet_name='Notes')
                    st.download_button(label="📥 Exporter en Excel (.xlsx)", data=buffer.getvalue(), 
                                       file_name=f"Notes_{univ_choisie}.xlsx", mime="application/vnd.ms-excel")
                except ImportError:
                    st.download_button(label="📥 Exporter en CSV", data=df.to_csv(index=False).encode('utf-8'), 
                                       file_name=f"Notes_{univ_choisie}.csv", mime="text/csv")
            else:
                st.info("Aucune donnée disponible.")

        # SECTION 2 : SAISIE DES NOTES
        elif menu == "Saisie des Notes":
            st.subheader("📝 Saisie des notes")
            classe_sel = st.selectbox("Classe", ["L1", "L2", "L3", "M1", "M2"])
            titre_note = st.text_input("Titre de la note")
            eleves = pd.read_sql('SELECT id, nom, prenom FROM eleves WHERE universite = ? AND classe = ?', 
                                 conn, params=(univ_choisie, classe_sel))
            if not eleves.empty:
                with st.form("form_notes"):
                    dict_notes = {}
                    for i, row in eleves.iterrows():
                        dict_notes[row['id']] = st.number_input(f"{row['nom']} {row['prenom']}", min_value=0.0, max_value=20.0, step=0.25)
                    if st.form_submit_button("Enregistrer"):
                        if titre_note:
                            for e_id, val in dict_notes.items():
                                c.execute('INSERT INTO notes (eleve_id, titre_note, note) VALUES (?,?,?)', (e_id, titre_note, val))
                            conn.commit()
                            st.success("Enregistré !")
            else:
                st.warning("Aucun élève trouvé.")

        # SECTION 3 : IMPORTER
        elif menu == "Importer Élèves (Excel)":
            st.subheader("📥 Importation")
            classe_dest = st.selectbox("Classe", ["L1", "L2", "L3", "M1", "M2"])
            file = st.file_uploader("Fichier .xlsx", type=['xlsx'])
            if file and st.button("Importer"):
                df_excel = pd.read_excel(file)
                for _, row in df_excel.iterrows():
                    c.execute('INSERT INTO eleves (nom, prenom, universite, classe) VALUES (?,?,?,?)', 
                              (row['nom'], row['prenom'], univ_choisie, classe_dest))
                conn.commit()
                st.success("Importé !")

        # SECTION 4 : SUJETS
        elif menu == "Gérer les Sujets":
            st.subheader("📁 Documents")
            tab_add, tab_view = st.tabs(["📤 Stocker", "🔎 Archives"])
            with tab_add:
                titre_s = st.text_input("Titre")
                mat_s = st.text_input("Matière")
                f_s = st.file_uploader("Fichier", type=['pdf', 'docx', 'xlsx', 'txt'])
                if st.button("Sauvegarder") and f_s and titre_s:
                    if not os.path.exists("archives"): os.makedirs("archives")
                    path = os.path.join("archives", f_s.name)
                    with open(path, "wb") as f: f.write(f_s.getbuffer())
                    c.execute('INSERT INTO sujets (titre, matiere, universite, fichier_path) VALUES (?,?,?,?)', (titre_s, mat_s, univ_choisie, path))
                    conn.commit()
                    st.success("Archivé !")
            with tab_view:
                sujets_df = pd.read_sql('SELECT id, titre, matiere, fichier_path FROM sujets WHERE universite = ?', conn, params=(univ_choisie,))
                for index, row in sujets_df.iterrows():
                    c1, c2 = st.columns([4, 1])
                    c1.write(f"📄 {row['titre']} ({row['matiere']})")
                    if os.path.exists(row['fichier_path']):
                        with open(row['fichier_path'], "rb") as f:
                            c2.download_button("Ouvrir", f, file_name=os.path.basename(row['fichier_path']), key=f"f_{row['id']}")

        # SECTION 5 : SUPPRESSION
        elif menu == "Suppression":
            st.subheader("🗑️ Nettoyage")
            option = st.selectbox("Cible", ["Une note spécifique", "Un sujet d'archive"])
            if option == "Une note spécifique":
                notes_list = pd.read_sql('''SELECT notes.id, eleves.nom, notes.titre_note FROM notes 
                                            JOIN eleves ON notes.eleve_id = eleves.id 
                                            WHERE eleves.universite = ?''', conn, params=(univ_choisie,))
                if not notes_list.empty:
                    to_del = st.selectbox("Note", notes_list.apply(lambda x: f"{x['id']} - {x['nom']} ({x['titre_note']})", axis=1))
                    if st.button("Supprimer"):
                        c.execute('DELETE FROM notes WHERE id = ?', (to_del.split(' - ')[0],))
                        conn.commit()
                        st.rerun()
            elif option == "Un sujet d'archive":
                sujets_list = pd.read_sql('SELECT id, titre FROM sujets WHERE universite = ?', conn, params=(univ_choisie,))
                if not sujets_list.empty:
                    to_del_s = st.selectbox("Sujet", sujets_list.apply(lambda x: f"{x['id']} - {x['titre']}", axis=1))
                    if st.button("Supprimer Sujet"):
                        res = c.execute('SELECT fichier_path FROM sujets WHERE id = ?', (to_del_s.split(' - ')[0],)).fetchone()
                        if res and os.path.exists(res[0]): os.remove(res[0])
                        c.execute('DELETE FROM sujets WHERE id = ?', (to_del_s.split(' - ')[0],))
                        conn.commit()
                        st.rerun()
