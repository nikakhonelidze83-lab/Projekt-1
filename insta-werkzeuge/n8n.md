# n8n: Kooperationsanfragen automatisch sortieren

[n8n](https://github.com/n8n-io/n8n) ist ein Baukasten für Abläufe. Hier sortiert er Kooperationsanfragen für Pfotenliebe aus Gmail, trägt sie in eine Google-Tabelle ein und legt einen **Antwortentwurf** an. Abgeschickt wird nie automatisch, du liest jeden Entwurf und klickst selbst auf Senden.

## 1. n8n starten

**Auf dem neuen PC** (kostenlos, läuft nur, wenn der PC an ist; verpasste Mails holt n8n beim nächsten Start nach):

1. [Docker Desktop](https://www.docker.com/products/docker-desktop/) installieren und starten.
2. In der Eingabeaufforderung:
   ```
   docker volume create n8n_data
   docker run -d --restart unless-stopped --name n8n -p 5678:5678 -e GENERIC_TIMEZONE=Europe/Berlin -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
   ```
3. Im Browser [http://localhost:5678](http://localhost:5678) öffnen und ein Konto anlegen (bleibt auf deinem PC).

**Auf einem Server** (immer an): siehe [postiz.md](postiz.md), Abschnitt „Ein Server für beides“.

## 2. Google verbinden

n8n braucht einen eigenen Google-Zugang (einmalig, ca. 10 Minuten):

1. [console.cloud.google.com](https://console.cloud.google.com) → neues Projekt „n8n“.
2. **APIs & Dienste → Bibliothek**: *Gmail API* und *Google Sheets API* aktivieren.
3. **OAuth-Zustimmungsbildschirm**: Typ *Extern*, dich selbst als Testnutzerin eintragen.
4. **Anmeldedaten → OAuth-Client-ID → Webanwendung**. Bei *Autorisierte Weiterleitungs-URIs* eintragen:
   `http://localhost:5678/rest/oauth2-credential/callback`
5. Client-ID und Secret in n8n eintragen (Credentials → *Gmail OAuth2* und *Google Sheets OAuth2*) und auf **Sign in with Google** klicken.

## 3. Tabelle anlegen

Neue Google-Tabelle „Kooperationen Pfotenliebe“ mit diesen Spalten in Zeile 1:

`Datum | Absender | E-Mail | Betreff | Auszug | Status`

## 4. Ablauf bauen (5 Bausteine)

1. **Gmail Trigger** – *Poll Times*: alle 15 Minuten. *Simplify* aus. Bei *Filters → Search* eintragen:
   ```
   (Kooperation OR Zusammenarbeit OR Collab OR collaboration OR Sponsoring OR "paid partnership" OR Produkttest OR "PR-Paket" OR Influencer) -label:Kooperation -from:me
   ```
2. **Gmail → Add Label to Message** – Label „Kooperation“ (vorher in Gmail anlegen), *Message ID* = `{{ $json.id }}`.
3. **Google Sheets → Append Row** – deine Tabelle, Spalten:
   - Datum `{{ $now.format('dd.MM.yyyy HH:mm') }}`
   - Absender `{{ $('Gmail Trigger').item.json.from.value[0].name }}`
   - E-Mail `{{ $('Gmail Trigger').item.json.from.value[0].address }}`
   - Betreff `{{ $('Gmail Trigger').item.json.subject }}`
   - Auszug `{{ $('Gmail Trigger').item.json.text.slice(0, 300) }}`
   - Status `neu`
4. **Gmail → Create Draft** – *Thread ID* = `{{ $('Gmail Trigger').item.json.threadId }}`, Empfänger wie oben, Betreff `Re: {{ $('Gmail Trigger').item.json.subject }}`, Text:
   ```
   Hallo {{ $('Gmail Trigger').item.json.from.value[0].name }},

   vielen Dank für deine Anfrage und dein Interesse an Pfotenliebe und Bela! 🐾
   Damit ich das gut einschätzen kann, schick mir bitte kurz:
   – welches Produkt bzw. welche Marke es ist,
   – welche Inhalte du dir vorstellst (Reel, Story, Beitrag) und bis wann,
   – ob es eine bezahlte Kooperation ist und welches Budget eingeplant ist.

   Liebe Grüße
   Nika & Bela
   ```
5. Oben rechts **Active** einschalten.

Danach findest du jede neue Anfrage in der Tabelle und einen fertigen Entwurf in Gmail unter *Entwürfe*. Bezahlte Kooperationen kennzeichnest du beim Posten in Instagram als „Bezahlte Partnerschaft“.

> Den Suchbegriff in Schritt 1 kannst du jederzeit erweitern, falls Anfragen durchrutschen.
