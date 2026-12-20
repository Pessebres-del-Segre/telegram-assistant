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

Amb Python 3.12 i la biblioteca estàndard, executa `python -m unittest -v`.
Les proves simulen el model i Telegram. Per arrencar el bot localment,
exporta les variables anteriors, inclosa NADAL_API_URL, i executa `python bot.py`.
