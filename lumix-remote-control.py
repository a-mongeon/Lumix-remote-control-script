import requests # Module permettant de réaliser des requêtes HTTP
import time # Module permettant d'utiliser la fonction sleep
import re # Module permettant de faire des expressions régulières
from ssdpy import SSDPClient # Module permettant de faire une découvert SSDP
import uuid # Module permettant de construire un identifiant client stable à partir de la MAC

hostname = "mac"
# Identifiant du client envoyé dans la requête d'appairage (champ "value").
# ATTENTION : ce n'est PAS l'UDN du boîtier. L'application officielle envoie un
# identifiant propre au CLIENT, au format "4D454930-0100-1000-8001-<MAC>".
# On le dérive de la MAC de la machine pour qu'il reste stable d'une exécution à
# l'autre : si l'identifiant changeait à chaque lancement, le boîtier redemanderait
# une validation manuelle à chaque connexion.
client_id = "4D454930-0100-1000-8001-" + format(uuid.getnode(), "012X")
choice = 0
debug = 1

print("Bienvenue!\n")

def response_ok(text): # Vérifie proprement qu'une réponse du boîtier indique un succès
    body = text.strip()
    # Réponses texte/plain, ex: "ok,GX8-1CF7E4,remote,encrypted"
    # (on exige "ok," pour ne pas confondre avec "ok_under_research")
    if body == "ok" or body.startswith("ok,"):
        return True
    # Réponses XML, ex: <camrply><result>ok</result></camrply>
    m = re.search(r'<result>\s*(.*?)\s*</result>', text, re.DOTALL)
    return bool(m) and m.group(1).strip() == "ok"

def ssdp(): # Cette fonction permet de faire la requête M-SEARCH via le protocole SSDP
    print("Découverte UPnP en cours...\n")
    client = SSDPClient()
    devices = client.m_search("ssdp:all")
    for device in devices:
        if "Panasonic-UPnP-MW" in device.get("server"):
            return device.get("location")
    print("Pas d'appareil1 Lumix/Panasonic détecté! Fermeture du script...\nMerci de vérifier que la machine est bien connectée au Wi-Fi de l'appareil photo et réessayer.")
    exit()

def peering(): # Cette fonction permet de faire l'appairage à l'appareil photo
    location = str(ssdp())
    global camera_ip_address # On déclare la variable camera_ip_address globale, pour s'en service dans la fonction capture
    camera_ip_address = re.search(r'(?<=http\:\/\/).*(?=\:\d)', location) # On utilise ici une expression régulière pour capturer l'adresse IP
    r = requests.get(location) # On fait une requête pour récupérer le document XML de description UPnP
    udn = re.search(r'(?<=<UDN>uuid:).*(?=</UDN>)', r.text) # On utilise ici une expression régulière pour capturer l'UDN de l'appareil photo contenu dans le document XML de description UPnP
    if debug == 1:
        print("DEBUG -> Fonction peering : L'URI du document XML de description UPnP est: " + str(location))
        print("DEBUG -> Fonction peering : L'adresse IP de l'appareil photo est: " + camera_ip_address.group())
        print("DEBUG -> Fonction peering : L'UDN de l'appareil photo est: " + udn.group())
        print("DEBUG -> Fonction peering : L'identifiant du client (value) est: " + client_id)
    r = requests.get('http://' + camera_ip_address.group() + ':80/cam.cgi?mode=accctrl&type=req_acc&value=' + client_id + '&value2=' + hostname) # On fait la requête d'appairage (value = identifiant du client, pas l'UDN du boîtier)
    if "ok_under_research" in r.text: # Le boîtier a reçu la demande mais attend une validation manuelle
        print("Le boîtier attend une validation. Accepte la connexion sur l'écran de l'appareil photo, puis relance l'appairage.")
        exit()
    if response_ok(r.text):
        r = requests.get('http://' + camera_ip_address.group() + ':80/cam.cgi?mode=setsetting&type=device_name&value=' + hostname)
        if response_ok(r.text):
            print("Connexion réussie à l'appareil photo (" + camera_ip_address.group() + ") !\nRetour au menu principal\n")
    else:
        print("Connection error :\n" + r.text)
        exit()

def capture():
    r = requests.get('http://' + camera_ip_address.group() + ':80/cam.cgi?mode=camcmd&value=capture')
    if response_ok(r.text):
        print("Capture réussie!")
    else:
        print("Capture échouée!")

def intervalometer():
    time_period = input("Sur combien de temps voulez-vous réaliser les prises de vue? (en secondes)\n")
    time_period = int(time_period)
    interval = input("Sur quelle intervalle de temps voulez-vous réaliser les prises de vue? (en secondes)\n")
    interval = int(interval)
    iteration = time_period // interval
    i = 1
    print("Il y aura donc " + str(iteration) + " prises de vue\n")
    choice = input("Voulez-vous continuer (0 pour non, 1 pour oui) ? Si oui, les prises de vue démarreront\n")
    choice = int(choice)
    if choice == 0 :
        exit()
    if choice == 1:
        while i <= iteration:
            print("Prise de vue n°" + str(i) + " :")
            capture()
            if i != iteration:
                time.sleep(interval)
            i = i + 1
        print("\nPrises de vue terminées! Retour au menu principal\n")
    
while choice != 4:
    print("Que souhaitez-vous faire ?\n")
    print("1. S'appairer avec l'appareil photo")
    print("2. Réaliser une prise de vue")
    print("3. Paramétrer une session de prise de vue avec un intervallomètre")
    print("4. Quitter le programme\n")
    choice = input("Choix ? (1, 2, 3 ou 4):\n")
    choice = int(choice)
    if choice == 1:
        peering()
    if choice == 2:
        capture()
    if choice == 3:
        intervalometer()
    if choice == 4:
        exit()
    if choice == 9:
        debug = 1
        print("Mode debug activé!\n")
