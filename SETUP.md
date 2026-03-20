# Communication Automation Bot — Guide d'installation

Automatise tes appels (Twilio Voice), WhatsApp (Business API) et Gmail avec Claude AI.

---

## Architecture

```
Appel entrant
  └─ iPhone → Call Forwarding → Numéro Twilio → Webhook → Claude AI → TTS réponse

WhatsApp
  └─ Message reçu → Webhook Meta → Claude AI → Réponse automatique

Gmail
  └─ Polling (toutes les N min) ou Pub/Sub → Claude AI → Auto-réponse + label
```

---

## 1. Prérequis

```bash
python 3.11+
pip install -r requirements.txt
```

---

## 2. Variables d'environnement

```bash
cp .env.example .env
# Édite .env avec tes vraies clés
```

---

## 3. Twilio (Appels)

1. Créer un compte sur [twilio.com](https://www.twilio.com)
2. Acheter un numéro de téléphone
3. Dans **Phone Numbers → Configure** :
   - Voice webhook URL : `https://TON_DOMAINE/webhooks/call/incoming`
   - Méthode : POST
4. **Sur iPhone** : Réglages → Téléphone → Renvoi d'appel → activer vers le numéro Twilio

---

## 4. WhatsApp Business API

1. Créer une app Meta sur [developers.facebook.com](https://developers.facebook.com)
2. Ajouter le produit **WhatsApp**
3. Générer un **System User Token** permanent (Business Settings)
4. Dans **WhatsApp → Configuration → Webhooks** :
   - URL : `https://TON_DOMAINE/webhooks/whatsapp`
   - Token de vérification : même valeur que `WHATSAPP_VERIFY_TOKEN` dans .env
   - S'abonner à : `messages`

---

## 5. Gmail API

1. Aller sur [console.cloud.google.com](https://console.cloud.google.com)
2. Créer un projet → Activer **Gmail API**
3. Créer des identifiants OAuth 2.0 (type : Desktop)
4. Télécharger `credentials.json` → placer à la racine du projet
5. Au premier lancement, une fenêtre navigateur s'ouvrira pour autoriser l'accès

---

## 6. Exposer le serveur (développement local)

```bash
# Option 1 : ngrok
ngrok http 8000
# Copie l'URL https dans BASE_URL du .env

# Option 2 : déployer sur un VPS/Railway/Render
```

---

## 7. Démarrer le bot

```bash
# Serveur webhooks (appels + WhatsApp)
python -m communication_bot.app

# Polling Gmail (terminal séparé)
pip install apscheduler
EMAIL_POLL_INTERVAL_MINUTES=5 python -m communication_bot.scheduler
```

---

## 8. Personnaliser le comportement IA

Modifier `OWNER_CONTEXT` dans `.env` :

```
OWNER_CONTEXT=Je suis médecin. Pour les urgences médicales, dis de composer le 15.
Pour les rendez-vous, dis que le secrétariat rappellera dans la journée.
```

---

## Endpoints disponibles

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/health` | Vérification de l'état |
| POST | `/webhooks/call/incoming` | Twilio — appel entrant |
| POST | `/webhooks/call/gather` | Twilio — résultat vocal |
| GET | `/webhooks/whatsapp` | Meta — vérification webhook |
| POST | `/webhooks/whatsapp` | Meta — message entrant |
| POST | `/admin/email/process` | Traiter les emails manuellement |
