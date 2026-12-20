# Assistent de Telegram dels Refranys de Nadal

L’assistent gestiona les botigues de la campanya activa i la cua de refranys.
Utilitza la mateixa API que el panell web. El backend selecciona l’any amb
`NADAL_YEAR` i desa les dades a SQLite.

## Desplegament a Coolify

1. Desplega primer el backend amb els camps `lat`, `lon` i `revision`.
   Actualitza també Angular perquè els usuaris vegin les ubicacions a «Com anar».
2. Crea un bot a @BotFather amb `/newbot`. Desactiva l’entrada en grups.
3. Crea un recurs Docker Compose amb aquest repositori i `/docker-compose.yml`.
   Configura una sola rèplica amb sortida HTTPS cap a Telegram, OpenAI i el backend.
   El bot fa long polling. No cal domini públic, port d’entrada ni webhook.
4. Defineix aquestes variables a Coolify abans de desplegar.

| Variable | Contingut |
| --- | --- |
| TELEGRAM_BOT_TOKEN | Token secret de BotFather |
| TELEGRAM_ADMIN_IDS | Identificadors numèrics dels usuaris autoritzats, separats per comes |
| NADAL_ADMIN_TOKEN | Mateix secret que al backend |
| OPENAI_API_KEY | Clau per a Chat Completions |
| OPENAI_MODEL | Model amb eines, per defecte gpt-4.1-mini |
| NADAL_API_URL | Per defecte https://innwater.eurecatprojects.com/water-governance |

Desa els secrets només a la configuració del servei. Envia `/start` al bot
des d’un compte autoritzat en un xat privat. Si Telegram retorna un 409,
comprova que el bot no tingui un webhook actiu o un altre procés fent polling.

## Desplegament a Render

Aquest bot fa long polling i no obre cap port HTTP. A Render crea un **Background Worker**
des del repositori `Pessebres-del-Segre/telegram-assistant`, amb el Dockerfile del projecte.
També pots crear-lo des del Blueprint `render.yaml`, que ja declara el servei com a worker.
No el despleguis com a Web Service, perquè Render n’esperarà un port i acabarà aturant-lo.
Atura el Web Service antic abans d’engegar el worker. Només un procés pot consumir
les actualitzacions de Telegram. Si el log mostra HTTP 409, comprova també si hi ha
un altre polling actiu o un webhook configurat.

Configura els secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_IDS`,
`NADAL_ADMIN_TOKEN` i `OPENAI_API_KEY` a l’entorn del worker. El fitxer Render
preconfigura `NADAL_API_URL` i `OPENAI_MODEL`. Desplega una sola instància.

El bot registra el servei i el codi HTTP dels errors de polling. Si Telegram retorna
HTTP 409, hi ha un altre consumidor de `getUpdates` o un webhook actiu. Atura
l’altre bot o elimina el webhook abans de tornar a iniciar aquest worker.

## Exemple d’ús

- «Quines botigues hi ha?»
- «Afegeix Forn Nou». Pots incloure l’adreça o deixar-la buida.
- Envia una ubicació de Telegram i escriu «Assigna aquesta ubicació al Forn Nou».
- «Canvia l’adreça del Forn Nou a Carrer Major, 7» o «Esborra les coordenades del Forn Nou».
- «Quins refranys esperen revisió?» i després «Valida el refrany 12».

La política ReAct alterna consultes d’eines i observacions durant un màxim
de sis iteracions per missatge. El model pot proposar un canvi per torn.
Comprova la fitxa i prem **Confirma** per executar-lo. Un missatge nou
substitueix la proposta anterior. La sessió caduca després de deu minuts
d’inactivitat i es perd en reiniciar. `/cancel` esborra la conversa del procés.

Els textos del xat i els resultats de les eines, inclosos els refranys pendents
i les ubicacions de les botigues consultades, es processen amb OpenAI.
Comparteix només ubicacions destinades a ser públiques.

## Desenvolupament

Amb Python 3.12, executa `python -m pip install -r requirements.txt` i després `python -m unittest -v`.
Les proves simulen el model i Telegram. Per arrencar el bot localment,
exporta les variables anteriors, inclosa NADAL_API_URL, i executa `python bot.py`.

## Posts dels patrocinadors

En un xat privat autoritzat, envia una foto amb el nom de l’establiment
al peu. També pots enviar primer la foto i després el nom, o escriure
`/post Floristeria Violeta` i adjuntar la foto al missatge següent.
Pots cancel·lar amb `/cancel`. El bot retorna un document PNG de 1080 × 1440.
Les fotos es processen en memòria amb Pillow. Aquesta operació és local
al bot i no requereix cap crida al model.

Admet JPEG, PNG i WebP fins a 20 MB i 32 megapíxels. La foto es retalla
pel centre per omplir la finestra. Deixa la cara i els elements importants
a la part central. El nom pot tenir fins a 90 caràcters.

Per generar un post des del terminal sense credencials:

```sh
python post.py "Floristeria Violeta" foto.jpg patrocinador.png
```

Per canviar el disseny a Canva, importa els dos PNG a pàgines separades de
1080 × 1440 i exporta cada pàgina en PNG amb transparència. Conserva els noms.

- `assets/fons.png` té una finestra transparent. El generador ajusta la foto
  als límits d’aquesta finestra i la posa darrere del fons.
- `assets/superposicio.png` conté el títol, el caganer i el cartell buit.
  El nom es dibuixa al final. Si mous el cartell, actualitza `NAME_CENTER`
  i `ANGLE` a `post.py`.

Reconstrueix la imatge Docker després de canviar les capes. `python make_template.py`
regenera la plantilla vermella i sobreescriu els dos PNG. Les fonts Outfit i
Shrikhand inclouen les llicències OFL a `assets/`.
