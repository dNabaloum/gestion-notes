

import streamlit as st
import sqlite3
import pandas as pd
import os

# --- CONFIGURATION DE LA BASE DE DONNÉES ---
conn = sqlite3.connect('gestion_scolaire.db', check_same_thread=False)
c = conn.cursor()

def init_db():
    c.execute('CREATE TABLE IF NOT EXISTS eleves (id INTEGER PRIMARY KEY, nom TEXT, prenom TEXT, classe TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS sujets (id INTEGER PRIMARY KEY, titre TEXT, matiere TEXT, fichier_path TEXT)')
    c.execute('''CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY, 
                    eleve_id INTEGER, 
                    sujet_id INTEGER, 
                    note REAL,
                    FOREIGN KEY(eleve_id) REFERENCES eleves(id),
                    FOREIGN KEY(sujet_id) REFERENCES sujets(id))''')
    conn.commit()

init_db()

# --- INTERFACE STREAMLIT ---
st.title("🎓 Gestionnaire de Notes & Sujets")

menu = ["Tableau de bord", "Ajouter Élève", "Gérer Sujets", "Saisir Notes"]
choix = st.sidebar.selectbox("Menu", menu)

# --- SECTION : AJOUTER ÉLÈVE ---
if choix == "Ajouter Élève":
    st.subheader("Enregistrer un nouvel élève")
    nom = st.text_input("Nom")
    prenom = st.text_input("Prénom")
    classe = st.selectbox("Classe", ["Licence 1", "Licence 2", "Licence 3"])
    
    if st.button("Sauvegarder l'élève"):
        c.execute('INSERT INTO eleves (nom, prenom, classe) VALUES (?,?,?)', (nom, prenom, classe))
        conn.commit()
        st.success(f"Élève {prenom} {nom} ajouté avec succès !")

# --- SECTION : GÉRER SUJETS ---
elif choix == "Gérer Sujets":
    st.subheader("Stocker un nouveau sujet de devoir")
    titre = st.text_input("Titre du devoir (ex: DST N°1)")
    matiere = st.text_input("Matière")
    fichier = st.file_uploader("Téléverser le sujet (PDF, Word)", type=['pdf', 'docx', 'txt'])
    
    if st.button("Enregistrer le sujet"):
        if fichier:
            # Créer un dossier 'sujets' s'il n'existe pas
            if not os.path.exists("sujets_archives"):
                os.makedirs("sujets_archives")
            
            path = os.path.join("sujets_archives", fichier.name)
            with open(path, "wb") as f:
                f.write(fichier.getbuffer())
            
            c.execute('INSERT INTO sujets (titre, matiere, fichier_path) VALUES (?,?,?)', (titre, matiere, path))
            conn.commit()
            st.success("Sujet archivé !")

# --- SECTION : SAISIR NOTES ---
elif choix == "Saisir Notes":
    st.subheader("Attribution des notes")
    
    # Récupération des données pour les menus déroulants
    eleves = pd.read_sql('SELECT id, nom, prenom FROM eleves', conn)
    sujets = pd.read_sql('SELECT id, titre FROM sujets', conn)
    
    if not eleves.empty and not sujets.empty:
        eleve_nom = st.selectbox("Sélectionner l'élève", eleves['nom'] + " " + eleves['prenom'])
        eleve_id = eleves.iloc[eleves[eleves['nom'] + " " + eleves['prenom'] == eleve_nom].index[0]]['id']
        
        sujet_titre = st.selectbox("Sélectionner le devoir", sujets['titre'])
        sujet_id = sujets.iloc[sujets[sujets['titre'] == sujet_titre].index[0]]['id']
        
        note_valeur = st.number_input("Note obtenue", min_value=0.0, max_value=20.0, step=0.25)
        
        if st.button("Valider la note"):
            c.execute('INSERT INTO notes (eleve_id, sujet_id, note) VALUES (?,?,?)', (int(eleve_id), int(sujet_id), note_valeur))
            conn.commit()
            st.success("Note enregistrée !")
    else:
        st.warning("Veuillez d'abord ajouter des élèves et des sujets.")

# --- SECTION : TABLEAU DE BORD ---
# --- SECTION : TABLEAU DE BORD ---
# --- SECTION : TABLEAU DE BORD ---
elif choix == "Tableau de bord":
    st.subheader("📚 Consultation et Gestion des données")
    
    tab1, tab2 = st.tabs(["Tableau des Notes", "Liste des Sujets"])
    
    with tab1:
        # On récupère les notes avec l'ID pour pouvoir les supprimer
        query = '''
        SELECT notes.id, eleves.nom, eleves.prenom, sujets.titre, notes.note 
        FROM notes 
        JOIN eleves ON notes.eleve_id = eleves.id 
        JOIN sujets ON notes.sujet_id = sujets.id
        '''
        df = pd.read_sql(query, conn)
        
        if not df.empty:
            st.dataframe(df.drop(columns=['id'])) # On affiche tout sauf l'ID technique
            
            st.write("---")
            st.write("🗑️ **Zone de suppression**")
            # Liste déroulante pour choisir quelle note supprimer
            liste_suppr = df.apply(lambda x: f"ID:{x['id']} - {x['nom']} ({x['titre']}: {x['note']})", axis=1)
            note_a_supprimer = st.selectbox("Sélectionnez une note à effacer", liste_suppr)
            
            if st.button("Confirmer la suppression de la note"):
                id_to_del = note_a_supprimer.split("ID:")[1].split(" -")[0]
                c.execute('DELETE FROM notes WHERE id = ?', (id_to_del,))
                conn.commit()
                st.warning(f"Note supprimée. Actualisez la page.")
                st.rerun() # Relance l'app pour mettre à jour le tableau
        else:
            st.info("Aucune note enregistrée.")

    with tab2:
        st.write("Retrouvez ici les fichiers des devoirs :")
        sujets_df = pd.read_sql('SELECT id, titre, matiere, fichier_path FROM sujets', conn)
        
        if not sujets_df.empty:
            for index, row in sujets_df.iterrows():
                col1, col2, col3 = st.columns([3, 1, 1])
                col1.write(f"**{row['titre']}** ({row['matiere']})")
                
                # Bouton Ouvrir
                if row['fichier_path'] and os.path.exists(row['fichier_path']):
                    with open(row['fichier_path'], "rb") as f:
                        col2.download_button(label="Ouvrir", data=f, file_name=os.path.basename(row['fichier_path']), key=f"open_{row['id']}")
                
                # Bouton Supprimer le sujet
                if col3.button("Supprimer", key=f"del_sujet_{row['id']}"):
                    c.execute('DELETE FROM sujets WHERE id = ?', (row['id'],))
                    c.execute('DELETE FROM notes WHERE sujet_id = ?', (row['id'],)) # Supprime aussi les notes liées
                    conn.commit()
                    if row['fichier_path'] and os.path.exists(row['fichier_path']):
                        os.remove(row['fichier_path']) # Supprime le fichier physique
                    st.rerun()
        else:
            st.info("Aucun sujet stocké.")
