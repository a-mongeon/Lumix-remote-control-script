import requests # Module permettant de réaliser des requêtes HTTP
import time # Module permettant d'utiliser la fonction sleep
import re # Module permettant de faire des expressions régulières
from ssdpy import SSDPClient # Module permettant de faire une découverte SSDP
import uuid # Module permettant de construire un identifiant client stable à partir de la MAC
import sys # Module permettant d'utiliser sys.exit() pour quitter proprement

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
TIMEOUT = 10 # Délai max (secondes) d'une requête vers le boîtier, pour ne pas bloquer indéfiniment
camera_ip_address = None # Adresse IP du boîtier, renseignée seulement après un appairage réussi

class CameraError(Exception): # Erreur réseau ou protocole lors d'un échange avec le boîtier
    pass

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

def camera_get(url): # Requête HTTP vers le boîtier, avec timeout ; lève CameraError en cas d'échec réseau
    try:
        return requests.get(url, timeout=TIMEOUT)
    except requests.exceptions.RequestException as e:
        raise CameraError("échec réseau (" + str(e) + ")")

def ask_int(prompt): # Lit un entier au clavier, en redemandant tant que la saisie n'est pas valide
    while True:
        try:
            return int(input(prompt))
        except ValueError:
            print("Merci d'entrer un nombre entier valide.")

def require_paired(): # Vérifie qu'un appairage a eu lieu avant une commande qui a besoin de l'IP du boîtier
    if camera_ip_address is None:
        print("Appaire-toi d'abord avec l'appareil photo (option 1).\n")
        return False
    return True

def ssdp(): # Cette fonction permet de faire la requête M-SEARCH via le protocole SSDP
    print("Découverte UPnP en cours...\n")
    client = SSDPClient()
    devices = client.m_search("ssdp:all")
    for device in devices:
        if "Panasonic-UPnP-MW" in device.get("server"):
            return device.get("location")
    raise CameraError("aucun boîtier Lumix/Panasonic détecté — vérifie que la machine est connectée au Wi-Fi de l'appareil photo")

def peering(): # Cette fonction permet de faire l'appairage à l'appareil photo
    global camera_ip_address # On déclare la variable globale, qu'on ne renseignera qu'après un appairage confirmé
    location = str(ssdp())
    match = re.search(r'(?<=http\:\/\/).*(?=\:\d)', location) # On capture l'adresse IP dans l'URI UPnP
    if match is None:
        print("Impossible d'extraire l'adresse IP du boîtier. Retour au menu principal.\n")
        return
    ip = match.group() # Chaîne locale tant que l'appairage n'est pas confirmé
    r = camera_get(location) # On fait une requête pour récupérer le document XML de description UPnP
    udn = re.search(r'(?<=<UDN>uuid:).*(?=</UDN>)', r.text) # On capture l'UDN de l'appareil photo dans le document XML de description UPnP
    if debug == 1:
        print("DEBUG -> Fonction peering : L'URI du document XML de description UPnP est: " + str(location))
        print("DEBUG -> Fonction peering : L'adresse IP de l'appareil photo est: " + ip)
        print("DEBUG -> Fonction peering : L'UDN de l'appareil photo est: " + (udn.group() if udn else "(introuvable)"))
        print("DEBUG -> Fonction peering : L'identifiant du client (value) est: " + client_id)
    r = camera_get('http://' + ip + ':80/cam.cgi?mode=accctrl&type=req_acc&value=' + client_id + '&value2=' + hostname) # On fait la requête d'appairage (value = identifiant du client, pas l'UDN du boîtier)
    if "ok_under_research" in r.text: # Le boîtier a reçu la demande mais attend une validation manuelle
        print("Le boîtier attend une validation. Accepte la connexion sur l'écran de l'appareil photo, puis relance l'appairage.")
        return
    if not response_ok(r.text):
        raise CameraError("appairage refusé par le boîtier : " + r.text.strip())
    r = camera_get('http://' + ip + ':80/cam.cgi?mode=setsetting&type=device_name&value=' + hostname)
    if not response_ok(r.text):
        raise CameraError("initialisation refusée par le boîtier : " + r.text.strip())
    camera_ip_address = ip # On ne publie l'IP qu'une fois l'appairage réellement confirmé
    print("Connexion réussie à l'appareil photo (" + camera_ip_address + ") !\nRetour au menu principal\n")

def capture(): # Déclenche une prise de vue ; renvoie True si le boîtier a accepté, False sinon. Peut lever CameraError (réseau)
    if not require_paired():
        return False
    r = camera_get('http://' + camera_ip_address + ':80/cam.cgi?mode=camcmd&value=capture')
    return response_ok(r.text)

def intervalometer():
    if not require_paired():
        return
    time_period = ask_int("Sur combien de temps voulez-vous réaliser les prises de vue? (en secondes)\n")
    interval = ask_int("Sur quel intervalle de temps voulez-vous réaliser les prises de vue? (en secondes)\n")
    if interval <= 0:
        print("L'intervalle doit être supérieur à 0. Retour au menu principal.\n")
        return
    iteration = time_period // interval
    if iteration < 1:
        print("La durée est trop courte pour cet intervalle : aucune prise de vue. Retour au menu principal.\n")
        return
    print("Il y aura donc " + str(iteration) + " prises de vue\n")
    choice = ask_int("Voulez-vous continuer (0 pour non, 1 pour oui) ? Si oui, les prises de vue démarreront\n")
    if choice != 1:
        print("Session annulée. Retour au menu principal.\n")
        return
    reussies = 0
    i = 1
    while i <= iteration:
        try:
            if capture():
                reussies = reussies + 1
                print("Prise de vue n°" + str(i) + "/" + str(iteration) + " : OK")
            else:
                print("Prise de vue n°" + str(i) + "/" + str(iteration) + " : refusée par le boîtier")
        except CameraError as e: # Un échec réseau sur une pose ne doit pas tuer toute la session
            print("Prise de vue n°" + str(i) + "/" + str(iteration) + " : " + str(e) + " — on continue")
        if i != iteration:
            time.sleep(interval)
        i = i + 1
    print("\nTerminé : " + str(reussies) + "/" + str(iteration) + " prises réussies. Retour au menu principal\n")
    
while choice != 4:
    print("Que souhaitez-vous faire ?\n")
    print("1. S'appairer avec l'appareil photo")
    print("2. Réaliser une prise de vue")
    print("3. Paramétrer une session de prise de vue avec un intervallomètre")
    print("4. Quitter le programme\n")
    choice = ask_int("Choix ? (1, 2, 3 ou 4):\n")
    try:
        if choice == 1:
            peering()
        if choice == 2:
            print("Capture réussie!" if capture() else "Capture échouée!")
        if choice == 3:
            intervalometer()
        if choice == 4:
            sys.exit()
        if choice == 9:
            debug = 1
            print("Mode debug activé!\n")
    except CameraError as e: # On revient au menu au lieu de planter
        print("Erreur : " + str(e) + "\n")
