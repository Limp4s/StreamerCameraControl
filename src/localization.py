"""Stable translation IDs. The source table requires one non-empty value per language and key."""
from .config import LANGUAGES

# key | English | Ukrainian | Russian | Portuguese | Czech | French
_SOURCE = """app.title|Streamer Camera Control|Streamer Camera Control|Streamer Camera Control|Streamer Camera Control|Streamer Camera Control|Streamer Camera Control
camera.device|Select Physical Camera|Виберіть фізичну камеру|Выберите физическую камеру|Selecionar câmera física|Vyberte fyzickou kameru|Choisir la caméra physique
camera.empty|No physical cameras detected|Фізичних камер не знайдено|Физические камеры не найдены|Nenhuma câmera física encontrada|Nebyla nalezena žádná fyzická kamera|Aucune caméra physique détectée
camera.disconnected|Selected camera disconnected|Вибрану камеру від’єднано|Выбранная камера отключена|Câmera selecionada desconectada|Vybraná kamera je odpojená|La caméra sélectionnée est déconnectée
camera.scanning|Looking for cameras…|Пошук камер…|Поиск камер…|Procurando câmeras…|Vyhledávám kamery…|Recherche des caméras…
camera.failed|Could not list cameras. Retrying…|Не вдалося отримати список камер. Повторна спроба…|Не удалось получить список камер. Повторная попытка…|Falha ao listar câmeras. Tentando novamente…|Kamery nelze načíst. Zkouším to znovu…|Impossible de lister les caméras. Nouvelle tentative…
camera.unnamed|Physical camera {number}|Фізична камера {number}|Физическая камера {number}|Câmera física {number}|Fyzická kamera {number}|Caméra physique {number}
error.camera|Could not open the selected camera. Check the connection and permissions.|Не вдалося відкрити камеру. Перевірте підключення та дозволи.|Не удалось открыть выбранную камеру. Проверьте подключение и разрешения.|Não foi possível abrir a câmera. Verifique a conexão e as permissões.|Vybranou kameru nelze spustit. Zkontrolujte připojení a oprávnění.|Impossible d’ouvrir la caméra sélectionnée. Vérifiez le branchement et les autorisations.
settings.theme|Theme|Тема|Тема|Tema|Motiv|Thème
settings.dark|Dark (Black)|Темна (чорна)|Тёмная (чёрная)|Escuro (preto)|Tmavý (černý)|Sombre (noir)
settings.light|Light|Світла|Светлая|Claro|Světlý|Clair
settings.copy|Export configuration|Експортувати конфігурацію|Экспорт конфигурации|Exportar configuração|Exportovat konfiguraci|Exporter la configuration
settings.paste|Import configuration|Імпортувати конфігурацію|Импорт конфигурации|Importar configuração|Importovat konfiguraci|Importer une configuration
settings.copied|Configuration saved to {path}|Конфігурацію збережено у файлі {path}|Конфигурация сохранена в файле {path}|Configuração salva em {path}|Konfigurace byla uložena do souboru {path}|Configuration enregistrée dans {path}
settings.filter|Configuration (*.txt)|Конфігурація (*.txt)|Конфигурация (*.txt)|Configuração (*.txt)|Konfigurace (*.txt)|Configuration (*.txt)
settings.txt_only|Choose a file with the .txt extension.|Виберіть файл із розширенням .txt.|Выберите файл с расширением .txt.|Escolha um arquivo com extensão .txt.|Vyberte soubor s příponou .txt.|Choisissez un fichier portant l’extension .txt.
nav.home|Home|Головна|Главная|Início|Domů|Accueil
nav.settings|Settings|Налаштування|Настройки|Configurações|Nastavení|Paramètres
nav.bindings|Bindings|Прив’язки|Привязки|Atribuições|Přiřazení|Raccourcis
nav.scripts|My scripts|Мої скрипти|Мои скрипты|Meus scripts|Moje skripty|Mes scripts
nav.sections|Sections|Розділи|Разделы|Seções|Sekce|Sections
camera.preview|Camera preview|Зображення з камери|Изображение с камеры|Prévia da câmera|Náhled kamery|Aperçu de la caméra
camera.start|▶ Start camera|▶ Увімкнути камеру|▶ Включить камеру|▶ Iniciar câmera|▶ Spustit kameru|▶ Démarrer la caméra
camera.stop|■ Stop camera|■ Зупинити камеру|■ Остановить камеру|■ Parar câmera|■ Zastavit kameru|■ Arrêter la caméra
camera.idle|Camera is off. Press Start camera.|Камеру вимкнено. Натисніть «Увімкнути камеру».|Камера выключена. Нажмите «Включить камеру».|A câmera está desligada. Selecione Iniciar câmera.|Kamera je vypnutá. Klikněte na Spustit kameru.|La caméra est éteinte. Cliquez sur « Démarrer la caméra ».
camera.loading|Opening camera and models…|Запуск камери та моделей…|Запуск камеры и моделей…|Iniciando câmera e modelos…|Spouštím kameru a načítám modely…|Ouverture de la caméra et chargement des modèles…
camera.reconfiguring|Applying camera settings…|Застосування налаштувань камери…|Применение настроек камеры…|Aplicando configurações da câmera…|Používám nové nastavení kamery…|Application des réglages de la caméra…
camera.stopping|Releasing camera resources…|Звільнення ресурсів камери…|Освобождение ресурсов камеры…|Liberando recursos da câmera…|Uvolňuji prostředky kamery…|Libération des ressources de la caméra…
camera.reconnecting|Camera disconnected. Reconnecting ({attempt}/{max})…|Камеру від’єднано. Повторне з’єднання ({attempt}/{max})…|Камера отключена. Переподключение ({attempt}/{max})…|Câmera desconectada. Reconectando ({attempt}/{max})…|Kamera byla odpojena. Obnovuji připojení ({attempt}/{max})…|Caméra déconnectée. Reconnexion ({attempt}/{max})…
camera.no_frame|No camera frame. Commands paused.|Немає кадру з камери. Команди призупинено.|Нет кадра с камеры. Команды приостановлены.|Sem quadro da câmera. Comandos pausados.|Kamera neposílá obraz. Příkazy jsou pozastaveny.|Aucune image reçue. Commandes en pause.
camera.physical|Physical camera|Фізична камера|Физическая камера|Câmera física|Fyzická kamera|Caméra physique
camera.resolution|Capture resolution|Роздільна здатність захоплення|Разрешение захвата|Resolução de captura|Rozlišení obrazu|Résolution de capture
camera.rate|{value} FPS|{value} FPS|{value} FPS|{value} FPS|{value} FPS|{value} i/s
camera.fps|Requested FPS|Бажана частота кадрів|Запрашиваемая частота кадров|FPS solicitado|Snímková frekvence|Fréquence d’images
camera.running|Camera running|Камера працює|Камера работает|Câmera em execução|Kamera je spuštěná|Caméra en marche
camera.off|Camera stopped|Камеру зупинено|Камера остановлена|Câmera parada|Kamera je zastavená|Caméra arrêtée
state.STOPPED|Stopped|Зупинено|Остановлено|Parada|Zastaveno|À l’arrêt
state.STARTING|Starting|Запуск|Запуск|Iniciando|Spouštění|Démarrage
state.RUNNING|Running|Працює|Работает|Em execução|Spuštěno|En marche
state.RECONFIGURING|Reconfiguring|Переналаштування|Перенастройка|Reconfigurando|Změna nastavení|Reconfiguration
state.STOPPING|Stopping|Зупинка|Остановка|Parando|Zastavování|Arrêt en cours
state.ERROR|Error|Помилка|Ошибка|Erro|Chyba|Erreur
virtual.title|Virtual camera|Віртуальна камера|Виртуальная камера|Câmera virtual|Virtuální kamera|Caméra virtuelle
virtual.enabled|Output to virtual camera (OBS / Discord / Zoom)|Виводити відео у віртуальну камеру (OBS / Discord / Zoom)|Выводить видео в виртуальную камеру (OBS / Discord / Zoom)|Enviar vídeo à câmera virtual (OBS / Discord / Zoom)|Výstup do virtuální kamery (OBS / Discord / Zoom)|Diffuser sur la caméra virtuelle (OBS / Discord / Zoom)
virtual.off|Virtual camera: off|Віртуальна камера: вимкнена|Виртуальная камера: выключена|Câmera virtual: desligada|Virtuální kamera je vypnutá|Caméra virtuelle désactivée
virtual.ready|Virtual camera: connected|Віртуальна камера: підключена|Виртуальная камера: подключена|Câmera virtual: conectada|Virtuální kamera je připojená|Caméra virtuelle connectée
virtual.error|Virtual camera unavailable. Physical preview continues.|Віртуальна камера недоступна. Фізична камера працює.|Виртуальная камера недоступна. Физическая камера продолжает работать.|Câmera virtual indisponível. A prévia física continua.|Virtuální kamera není dostupná. Náhled z fyzické kamery zůstává aktivní.|Caméra virtuelle indisponible. L’aperçu de la caméra physique reste actif.
virtual.waiting|Virtual camera: waiting|Віртуальна камера: очікування|Виртуальная камера: ожидание|Câmera virtual: aguardando|Čekám na virtuální kameru|Caméra virtuelle en attente
recognition.title|Recognition|Розпізнавання|Распознавание|Reconhecimento|Rozpoznávání|Reconnaissance
recognition.gesture|Current gesture|Поточний жест|Текущий жест|Gesto atual|Aktuální gesto|Geste actuel
recognition.hand|Hand|Рука|Рука|Mão|Ruka|Main
recognition.tracking|Tracking status|Стан відстеження|Состояние отслеживания|Estado do rastreamento|Stav sledování|État du suivi
recognition.last|Last action|Остання дія|Последнее действие|Última ação|Poslední akce|Dernière action
recognition.none|No actions performed|Дій ще не виконано|Действий ещё не выполнено|Nenhuma ação executada|Zatím neproběhla žádná akce|Aucune action effectuée
recognition.wait|Waiting for hands|Очікування рук|Ожидание рук|Aguardando mãos|Čekám na ruce v záběru|En attente des mains
recognition.found|Hands: {count}|Рук: {count}|Рук: {count}|Mãos: {count}|Počet rukou: {count}|Mains détectées : {count}
recognition.face_gate|Face not detected. Commands blocked.|Обличчя не виявлено. Команди заблоковано.|Лицо не обнаружено. Команды заблокированы.|Rosto não detectado. Comandos bloqueados.|Obličej nebyl nalezen. Příkazy jsou zablokovány.|Aucun visage détecté. Commandes bloquées.
recognition.face_count|Faces: {count}|Облич: {count}|Лиц: {count}|Rostos: {count}|Počet obličejů: {count}|Visages : {count}
recognition.face_error|Face detector unavailable|Детектор облич недоступний|Детектор лиц недоступен|Detector de rostos indisponível|Detekce obličeje není dostupná|Détection des visages indisponible
recognition.sync|Waiting for everyone to show the same gesture with the same hand.|Усі учасники мають показати однаковий жест тією самою рукою.|Жду, пока все участники покажут одинаковый жест одной и той же рукой.|Aguardando todos fazerem o mesmo gesto com a mesma mão.|Čekám, až všichni ukážou stejné gesto stejnou rukou.|Chaque personne doit faire le même geste avec la même main.
recognition.ready|Commands ready|Команди готові|Команды готовы|Comandos prontos|Příkazy jsou připraveny|Commandes prêtes
recognition.neutral|Remove hands from frame to arm commands|Приберіть руки з кадру, щоб активувати команди|Уберите руки из кадра, чтобы активировать команды|Retire as mãos do quadro para ativar os comandos|Pro aktivaci příkazů dejte ruce mimo záběr|Retirez vos mains du champ pour activer les commandes.
recognition.paused|Commands paused|Команди призупинено|Команды приостановлены|Comandos pausados|Příkazy jsou pozastaveny|Commandes en pause
hand.LEFT|Left hand|Ліва рука|Левая рука|Mão esquerda|Levá ruka|Main gauche
hand.RIGHT|Right hand|Права рука|Правая рука|Mão direita|Pravá ruka|Main droite
hand.BOTH|Both hands|Обидві руки|Обе руки|Ambas as mãos|Obě ruce|Les deux mains
hand.UNKNOWN|Uncertain hand|Невизначена рука|Неопределённая рука|Mão incerta|Neurčená ruka|Main indéterminée
gesture.THUMB_UP|Thumb up|Великий палець угору|Большой палец вверх|Polegar para cima|Palec nahoru|Pouce levé
gesture.PINKY|Pinky|Мізинець|Мизинец|Dedo mínimo|Malíček|Auriculaire
gesture.ONE|One finger|Один палець|Один палец|Um dedo|Jeden prst|Un doigt
gesture.PEACE|Two fingers|Два пальці|Два пальца|Dois dedos|Dva prsty|Deux doigts
gesture.THREE|Three fingers|Три пальці|Три пальца|Três dedos|Tři prsty|Trois doigts
gesture.FOUR|Four fingers|Чотири пальці|Четыре пальца|Quatro dedos|Čtyři prsty|Quatre doigts
gesture.OPEN_PALM|Open palm|Відкрита долоня|Открытая ладонь|Palma aberta|Otevřená dlaň|Paume ouverte
gesture.FIST|Fist|Кулак|Кулак|Punho|Pěst|Poing fermé
gesture.UNKNOWN|Unknown gesture|Невідомий жест|Неизвестный жест|Gesto desconhecido|Neznámé gesto|Geste inconnu
overlay.face|Face {index}|Обличчя {index}|Лицо {index}|Rosto {index}|Obličej {index}|Visage {index}
settings.title|Camera and visibility|Камера та видимість|Камера и видимость|Câmera e visualização|Kamera a zobrazení|Caméra et visibilité
settings.language|Interface language|Мова інтерфейсу|Язык интерфейса|Idioma da interface|Jazyk rozhraní|Langue de l’interface
settings.autostart|Start with Windows|Запускати разом із Windows|Запускать вместе с Windows|Iniciar com o Windows|Spouštět při startu Windows|Lancer au démarrage de Windows
settings.mirror|Mirror camera image|Дзеркальне зображення|Зеркальное изображение|Espelhar imagem|Zrcadlit obraz kamery|Afficher l’image en miroir
settings.swap_sides|Swap left/right recognition labels|Поміняти місцями ліву та праву руки|Поменять местами левую и правую руки|Trocar os rótulos esquerda/direita|Prohodit označení levé a pravé ruky|Inverser les mains gauche et droite
settings.swap_tip|Use only if the physical camera source reports anatomical sides reversed. This does not mirror the output.|Використовуйте, якщо джерело камери плутає анатомічні сторони. Це не віддзеркалює відео.|Используйте, если источник камеры путает анатомические стороны. Видео не отражается зеркально.|Use se a câmera reportar os lados anatômicos invertidos. Isso não espelha o vídeo.|Použijte jen tehdy, když kamera zaměňuje levou a pravou ruku. Obraz se nezrcadlí.|Activez cette option si la caméra confond la main gauche et la main droite. L’image reste inchangée.
settings.night|Low-light enhancement|Покращення видимості в темряві|Улучшение видимости в темноте|Melhorar visibilidade no escuro|Vylepšit obraz při slabém osvětlení|Améliorer l’image en faible luminosité
settings.face|Show face boxes|Показувати рамки облич|Показывать рамки лиц|Mostrar molduras de rostos|Zobrazovat rámečky kolem obličejů|Encadrer les visages
settings.gate|Require a face for gestures|Виконувати жести лише за наявності обличчя|Выполнять жесты только при наличии лица|Exigir um rosto para gestos|Vyžadovat obličej v záběru pro ovládání gesty|Exiger un visage pour activer les gestes
settings.overlay|Show hand skeleton overlay|Показувати скелет рук|Показывать скелет рук|Mostrar esqueleto das mãos|Zobrazit kostru ruky|Afficher le squelette des mains
settings.gamma|Gamma|Гама|Гамма|Gama|Gama|Gamma
settings.brightness|Brightness|Яскравість|Яркость|Brilho|Jas|Luminosité
settings.contrast|Contrast|Контрастність|Контрастность|Contraste|Kontrast|Contraste
settings.sharpness|Image sharpness|Чіткість зображення|Резкость изображения|Nitidez da imagem|Ostrost obrazu|Netteté
settings.saved|Settings saved|Налаштування збережено|Настройки сохранены|Configurações salvas|Nastavení uloženo|Paramètres enregistrés
settings.saving|Saving changes…|Збереження змін…|Сохранение изменений…|Salvando alterações…|Ukládám změny…|Enregistrement…
settings.unsaved|Changes could not be saved|Не вдалося зберегти зміни|Не удалось сохранить изменения|Não foi possível salvar as alterações|Změny se nepodařilo uložit|Impossible d’enregistrer les modifications
bindings.intro|Choose an action and hold time per gesture and hand. A valid Both hands binding takes priority.|Виберіть дію й час утримання для кожного жесту та руки. Дійсна прив’язка «Обидві руки» має пріоритет.|Выберите действие и время удержания для каждого жеста и руки. Действительная привязка «Обе руки» имеет приоритет.|Escolha uma ação e duração para cada gesto e mão. Uma atribuição válida de ambas as mãos tem prioridade.|Pro každé gesto a ruku zvolte akci a dobu držení. Platné přiřazení pro obě ruce má přednost.|Choisissez une action et une durée de maintien pour chaque geste et chaque main. Les raccourcis valides définis pour les deux mains sont prioritaires.
bindings.gesture|Gesture|Жест|Жест|Gesto|Gesto|Geste
bindings.action|Action|Дія|Действие|Ação|Akce|Action
bindings.target|Key / text / URL / script|Клавіша / текст / URL / скрипт|Клавиша / текст / URL / скрипт|Tecla / texto / URL / script|Klávesa / text / URL / skript|Cible de l’action
bindings.hold|Hold (s)|Утримання (с)|Удержание (с)|Duração (s)|Držet (s)|Maintien (s)
bindings.key_hint|Click and press up to three keys; use Clear to remove them.|Клацніть і натисніть до трьох клавіш; для видалення натисніть «Очистити».|Щёлкните и нажмите до трёх клавиш; для удаления нажмите «Очистить».|Clique e pressione até três teclas; use Limpar para removê-las.|Klikněte a stiskněte až tři klávesy. Tlačítkem Vymazat kombinaci odstraníte.|Cliquez, puis appuyez sur trois touches au maximum. Cliquez sur « Effacer » pour les supprimer.
bindings.target_hint|Enter the action target|Введіть ціль дії|Введите цель действия|Insira o destino da ação|Zadejte cíl akce|Texte ou URL
bindings.script_hint|Choose a registered script|Виберіть зареєстрований скрипт|Выберите зарегистрированный скрипт|Selecione um script registrado|Vyberte přidaný skript|Choisir un script
bindings.clear|Clear|Очистити|Очистить|Limpar|Vymazat|Effacer
action.none|No action|Немає дії|Нет действия|Nenhuma ação|Bez akce|Aucune action
action.key|Press key|Натиснути клавішу|Нажать клавишу|Pressionar tecla|Stisknout klávesu|Simuler une touche
action.text|Type text|Ввести текст|Ввести текст|Digitar texto|Napsat text|Saisir du texte
action.url|Open website|Відкрити вебсторінку|Открыть веб-страницу|Abrir página da web|Otevřít web|Ouvrir un site
action.script|Run script|Запустити скрипт|Запустить скрипт|Executar script|Spustit skript|Lancer un script
action.done|Executed: {binding}|Виконано: {binding}|Выполнено: {binding}|Executado: {binding}|Provedeno: {binding}|Action exécutée : {binding}
action.script_started|Script started|Скрипт запущено|Скрипт запущен|Script iniciado|Skript byl spuštěn|Script lancé
scripts.title|Registered scripts|Зареєстровані скрипти|Зарегистрированные скрипты|Scripts registrados|Přidané skripty|Scripts enregistrés
scripts.intro|Add trusted AHK, EXE, BAT or CMD files. Double-check their source before assigning a gesture.|Додайте довірені файли AHK, EXE, BAT або CMD. Перевірте їхнє походження перед прив’язуванням.|Добавьте доверенные файлы AHK, EXE, BAT или CMD. Проверьте их происхождение перед назначением жеста.|Adicione arquivos AHK, EXE, BAT ou CMD confiáveis. Verifique a origem antes de atribuir um gesto.|Přidejte důvěryhodné soubory AHK, EXE, BAT nebo CMD. Před přiřazením gesta ověřte jejich původ.|Ajoutez des fichiers AHK, EXE, BAT ou CMD de confiance. Vérifiez leur provenance avant de leur associer un geste.
scripts.add|Add script|Додати скрипт|Добавить скрипт|Adicionar script|Přidat skript|Ajouter un script
scripts.run|Run selected|Запустити вибраний|Запустить выбранный|Executar selecionado|Spustit vybraný|Lancer la sélection
scripts.remove|Remove|Видалити|Удалить|Remover|Odebrat|Retirer
scripts.drop|Drop trusted script files here|Перетягніть сюди довірені скрипти|Перетащите сюда доверенные скрипты|Solte scripts confiáveis aqui|Sem přetáhněte důvěryhodné skripty|Déposez ici vos scripts de confiance
scripts.note|AutoHotkey must be installed for AHK files. Scripts run with current user permissions.|Для AHK потрібен AutoHotkey. Скрипти виконуються з правами поточного користувача.|Для AHK необходим AutoHotkey. Скрипты запускаются с правами текущего пользователя.|O AutoHotkey é necessário para AHK. Scripts são executados com as permissões do usuário atual.|Soubory AHK vyžadují AutoHotkey. Skripty běží s oprávněními aktuálního uživatele.|Les fichiers AHK nécessitent AutoHotkey. Les scripts s’exécutent avec vos droits d’utilisateur.
scripts.filter|Scripts (*.ahk *.exe *.bat *.cmd)|Скрипти (*.ahk *.exe *.bat *.cmd)|Скрипты (*.ahk *.exe *.bat *.cmd)|Scripts (*.ahk *.exe *.bat *.cmd)|Skripty (*.ahk *.exe *.bat *.cmd)|Scripts (*.ahk *.exe *.bat *.cmd)
scripts.trust|Register the selected files? Register only files you know and trust. They can be run by gestures.|Зареєструвати вибрані файли? Додавайте лише відомі й довірені файли. Їх можна запускати жестами.|Зарегистрировать выбранные файлы? Добавляйте только известные и доверенные файлы. Их можно запускать жестами.|Registrar os arquivos selecionados? Adicione apenas arquivos conhecidos e confiáveis. Eles podem ser executados por gestos.|Přidat vybrané soubory? Přidávejte pouze soubory, kterým důvěřujete. Gesta je mohou spustit.|Enregistrer les fichiers sélectionnés ? N’ajoutez que des fichiers de confiance. Un geste pourra déclencher leur exécution.
scripts.rejected|Skipped unsupported or missing files: {files}|Пропущено непідтримувані або відсутні файли: {files}|Пропущены неподдерживаемые или отсутствующие файлы: {files}|Arquivos ausentes ou não compatíveis ignorados: {files}|Přeskočené nepodporované nebo chybějící soubory: {files}|Fichiers introuvables ou non pris en charge : {files}
scripts.select|Select a script first.|Спочатку виберіть скрипт.|Сначала выберите скрипт.|Selecione um script primeiro.|Nejprve vyberte skript.|Sélectionnez d’abord un script.
scripts.run_confirm|Run the selected script?|Запустити вибраний скрипт?|Запустить выбранный скрипт?|Executar o script selecionado?|Spustit vybraný skript?|Lancer le script sélectionné ?
scripts.remove_confirm|Remove the script and disable its gesture bindings?|Видалити скрипт і вимкнути його прив’язки?|Удалить скрипт и отключить его привязки?|Remover o script e desativar suas atribuições?|Odebrat skript a vypnout gesta, která ho spouštějí?|Retirer ce script et désactiver les raccourcis associés ?
tray.open|Open|Відкрити|Открыть|Abrir|Otevřít|Ouvrir
tray.hide|Hide to tray|Згорнути в трей|Свернуть в трей|Minimizar para a bandeja|Skrýt do oznamovací oblasti|Réduire dans la zone de notification
tray.stop|Stop camera|Зупинити камеру|Остановить камеру|Parar câmera|Zastavit kameru|Arrêter la caméra
tray.exit|Exit|Вийти|Выход|Sair|Ukončit|Quitter
tray.unavailable|System tray is unavailable; closing quits the application.|Системний трей недоступний; закриття завершує програму.|Системный трей недоступен; закрытие завершает приложение.|A bandeja está indisponível; fechar encerra o aplicativo.|Oznamovací oblast není dostupná. Zavřením okna aplikaci ukončíte.|La zone de notification est indisponible. Fermer la fenêtre quittera l’application.
common.ok|OK|Гаразд|ОК|OK|OK|OK
common.yes|Yes|Так|Да|Sim|Ano|Oui
common.no|No|Ні|Нет|Não|Ne|Non
common.cancel|Cancel|Скасувати|Отмена|Cancelar|Zrušit|Annuler
common.error|Error|Помилка|Ошибка|Erro|Chyba|Erreur
common.info|Information|Інформація|Информация|Informação|Informace|Information
common.warning|Warning|Попередження|Предупреждение|Aviso|Upozornění|Avertissement
common.none|—|—|—|—|—|—
common.seconds| s| с| с| s| s| s
dialog.location|Look in:|Тека:|Папка:|Pasta:|Hledat v:|Rechercher dans :
dialog.filename|File name:|Назва файлу:|Имя файла:|Nome do arquivo:|Název souboru:|Nom du fichier :
dialog.filetype|File type:|Тип файлу:|Тип файла:|Tipo de arquivo:|Typ souboru:|Type de fichier :
dialog.open|Open|Відкрити|Открыть|Abrir|Otevřít|Ouvrir
config.migrated|Old configuration migrated. A backup was created.|Стару конфігурацію перенесено. Створено резервну копію.|Старая конфигурация перенесена. Создана резервная копия.|Configuração antiga migrada. Uma cópia de segurança foi criada.|Stará konfigurace byla převedena. Byla vytvořena záloha.|Ancienne configuration mise à jour. Une copie de sauvegarde a été créée.
config.repaired|Invalid settings repaired. A backup was created.|Некоректні налаштування виправлено. Створено резервну копію.|Некорректные настройки исправлены. Создана резервная копия.|Configurações inválidas corrigidas. Uma cópia de segurança foi criada.|Neplatná nastavení byla opravena. Byla vytvořena záloha.|Paramètres incorrects réparés. Une copie de sauvegarde a été créée.
config.recovered|Corrupted configuration recovered from backup or defaults.|Пошкоджену конфігурацію відновлено з копії або типових налаштувань.|Повреждённая конфигурация восстановлена из копии или настроек по умолчанию.|Configuração corrompida recuperada de uma cópia ou dos padrões.|Poškozená konfigurace byla obnovena ze zálohy nebo nahrazena výchozím nastavením.|Configuration endommagée. Les paramètres ont été restaurés à partir d’une sauvegarde ou des valeurs par défaut.
error.config|Could not read or write configuration.|Не вдалося прочитати або зберегти конфігурацію.|Не удалось прочитать или сохранить конфигурацию.|Não foi possível ler ou salvar a configuração.|Konfiguraci se nepodařilo načíst nebo uložit.|Impossible de lire ou d’enregistrer la configuration.
error.model|Model integrity check or download failed.|Не вдалося перевірити або завантажити модель.|Не удалось проверить или загрузить модель.|Falha na verificação ou no download do modelo.|Model se nepodařilo ověřit nebo stáhnout.|Échec de la vérification ou du téléchargement du modèle.
error.processing|Frame processing failed. The camera was stopped.|Помилка обробки кадру. Камеру зупинено.|Ошибка обработки кадра. Камера остановлена.|Falha ao processar o quadro. A câmera foi parada.|Zpracování obrazu selhalo. Kamera byla zastavena.|Échec du traitement de l’image. La caméra a été arrêtée.
error.key|Unsupported or invalid key combination|Непідтримуване або некоректне поєднання клавіш|Неподдерживаемое или некорректное сочетание клавиш|Combinação de teclas inválida ou não suportada|Neplatná nebo nepodporovaná kombinace kláves|Combinaison de touches incorrecte ou non prise en charge
error.url|Invalid web address|Некоректна вебадреса|Некорректный веб-адрес|Endereço web inválido|Neplatná webová adresa|Adresse web incorrecte
error.script_missing|Script file is missing or unsupported|Файл скрипту відсутній або не підтримується|Файл скрипта отсутствует или не поддерживается|Arquivo de script ausente ou não suportado|Soubor skriptu chybí nebo není podporován|Fichier de script introuvable ou non pris en charge
error.script_unregistered|Script is not registered|Скрипт не зареєстровано|Скрипт не зарегистрирован|Script não registrado|Skript nebyl přidán|Script non enregistré
error.windows|This action requires Windows|Ця дія потребує Windows|Для этого действия необходима Windows|Esta ação exige Windows|Tato akce vyžaduje Windows|Cette action nécessite Windows
error.input|Windows denied or failed to deliver input.|Windows відхилила введення.|Windows отклонила ввод.|O Windows recusou a entrada.|Systém Windows zablokoval vstup nebo jej nedokázal předat.|Windows a refusé la saisie ou n’a pas pu la transmettre.
error.action|Unsupported action|Непідтримувана дія|Неподдерживаемое действие|Ação não suportada|Nepodporovaná akce|Action non prise en charge
error.action_detail|Could not execute action.|Не вдалося виконати дію.|Не удалось выполнить действие.|Não foi possível executar a ação.|Akci se nepodařilo provést.|Impossible d’exécuter l’action.
error.queue|Action queue is full. Command skipped.|Черга дій заповнена. Команду пропущено.|Очередь действий заполнена. Команда пропущена.|Fila de ações cheia. Comando ignorado.|Fronta akcí je plná. Příkaz byl přeskočen.|La file d’attente est pleine. La commande a été ignorée.
error.autostart|Could not change Windows startup setting.|Не вдалося змінити автозапуск Windows.|Не удалось изменить настройку автозапуска Windows.|Não foi possível alterar a inicialização do Windows.|Nastavení spuštění při startu Windows se nepodařilo změnit.|Impossible de modifier le lancement au démarrage de Windows.
error.instance|Another Streamer Camera Control instance is running.|Інший екземпляр Streamer Camera Control уже працює.|Другой экземпляр Streamer Camera Control уже запущен.|Outra instância do Streamer Camera Control está em execução.|Streamer Camera Control už běží.|Streamer Camera Control est déjà en cours d’exécution.
error.startup|Application initialization failed. See logs/crash.log.|Не вдалося запустити програму. Перегляньте logs/crash.log.|Не удалось запустить приложение. Проверьте logs/crash.log.|Falha ao iniciar o aplicativo. Consulte logs/crash.log.|Spuštění aplikace selhalo. Podrobnosti najdete v logs/crash.log.|Échec du démarrage de l’application. Consultez logs/crash.log.
error.quit_save|Changes could not be saved. Exit without saving?|Не вдалося зберегти зміни. Вийти без збереження?|Не удалось сохранить изменения. Выйти без сохранения?|Não foi possível salvar as alterações. Sair sem salvar?|Změny se nepodařilo uložit. Ukončit bez uložení?|Impossible d’enregistrer les modifications. Quitter sans enregistrer ?
error.shutdown_wait|The camera driver has not returned yet. Waiting for safe shutdown.|Драйвер камери ще не відповів. Очікування безпечного завершення.|Драйвер камеры ещё не ответил. Ожидание безопасного завершения.|O driver da câmera ainda não respondeu. Aguardando encerramento seguro.|Ovladač kamery zatím neodpověděl. Čekám na bezpečné ukončení.|Le pilote de la caméra ne répond pas encore. En attente d’un arrêt sécurisé.
shutdown.force|Exit now|Вийти зараз|Выйти сейчас|Sair agora|Ukončit ihned|Quitter maintenant
shutdown.force_confirm|The camera or action driver is still blocked. Force exit? Windows will close the process, but orderly driver cleanup cannot be guaranteed.|Драйвер камери або дій досі не відповідає. Завершити примусово? Windows закриє процес, але коректне звільнення ресурсів не гарантовано.|Драйвер камеры или действий не отвечает. Завершить принудительно? Windows закроет процесс, но корректное освобождение ресурсов не гарантировано.|O driver ainda está bloqueado. Forçar a saída? O Windows encerrará o processo, mas a liberação ordenada dos recursos não é garantida.|Ovladač kamery nebo vstupu stále nereaguje. Vynutit ukončení? Windows ukončí proces, ale ovladač se nemusí správně uvolnit.|Le pilote ne répond toujours pas. Forcer la fermeture ? Windows arrêtera le processus sans garantie de libération des ressources du pilote.
install.python|Windows 10/11 and CPython 3.11 or 3.12 x64 are required.|Потрібні Windows 10/11 та CPython 3.11 або 3.12 x64.|Необходимы Windows 10/11 и CPython 3.11 или 3.12 x64.|É necessário Windows 10/11 e CPython 3.11 ou 3.12 x64.|Je vyžadován systém Windows 10 nebo 11 a 64bitový CPython 3.11 nebo 3.12.|Windows 10 ou 11 et CPython 3.11 ou 3.12 en version 64 bits sont nécessaires.
install.virtual_ok|Virtual camera installed.|Віртуальну камеру встановлено.|Виртуальная камера установлена.|Câmera virtual instalada.|Virtuální kamera je nainstalována.|Caméra virtuelle installée.
install.done|Setup complete. Launch START.vbs.|Встановлення завершено. Запустіть START.vbs.|Установка завершена. Запустите START.vbs.|Instalação concluída. Execute START.vbs.|Instalace dokončena. Spusťte START.vbs.|Installation terminée. Lancez START.vbs.
driver.invalid_file|Missing or modified driver: {name}|Драйвер відсутній або змінений: {name}|Драйвер отсутствует или изменён: {name}|Driver ausente ou modificado: {name}|Chybějící nebo změněný ovladač: {name}|Pilote manquant ou modifié : {name}
driver.missing_reg|Missing registration utility: {path}|Відсутня утиліта реєстрації: {path}|Отсутствует утилита регистрации: {path}|Utilitário de registro ausente: {path}|Chybí nástroj pro registraci: {path}|Utilitaire d’enregistrement introuvable : {path}
driver.register|Register {name}: {code}|Реєстрація {name}: {code}|Регистрация {name}: {code}|Registro de {name}: {code}|Registrace souboru {name}: {code}|Enregistrement de {name} : {code}
driver.unregister|Unregister {name}: {code}|Скасування реєстрації {name}: {code}|Удаление регистрации {name}: {code}|Remoção do registro de {name}: {code}|Zrušení registrace souboru {name}: {code}|Désinscription de {name} : {code}
driver.rollback|Rollback incomplete. Use UninstallDriver.bat; check its return codes.|Відкат неповний. Використайте UninstallDriver.bat і перевірте коди завершення.|Откат неполный. Используйте UninstallDriver.bat и проверьте коды завершения.|Reversão incompleta. Use UninstallDriver.bat e confira os códigos de saída.|Změny nebyly zcela vráceny. Spusťte UninstallDriver.bat a zkontrolujte návratové kódy.|Annulation incomplète. Lancez UninstallDriver.bat et vérifiez les codes de retour.
driver.elevation|Administrator approval not obtained: {code}|Не отримано підтвердження адміністратора: {code}|Не получено подтверждение администратора: {code}|Autorização de administrador não obtida: {code}|Oprávnění správce nebylo uděleno: {code}|Autorisation de l’administrateur non obtenue : {code}
driver.usage|Usage on Windows: driver.py install or uninstall|Використання у Windows: driver.py install або uninstall|Использование в Windows: driver.py install или uninstall|Uso no Windows: driver.py install ou uninstall|Použití ve Windows: driver.py install nebo uninstall|Sous Windows, utilisez driver.py install ou driver.py uninstall
driver.failed|Driver operation failed: {detail}|Помилка операції з драйвером: {detail}|Ошибка операции с драйвером: {detail}|Falha na operação do driver: {detail}|Operace s ovladačem selhala: {detail}|Échec de l’opération sur le pilote : {detail}
install.invalid_icon|Invalid application icon: {path}|Некоректна піктограма програми: {path}|Повреждён значок приложения: {path}|Ícone do aplicativo inválido: {path}|Neplatná ikona aplikace: {path}|Icône de l’application non valide : {path}
install.smoke_ok|Dependency, model and font check passed.|Перевірку залежностей, моделей і шрифту пройдено.|Проверка зависимостей, моделей и шрифта пройдена.|Verificação de dependências, modelos e fonte concluída.|Kontrola závislostí, modelů a písma proběhla úspěšně.|Dépendances, modèles et police vérifiés.
error.invalid_binding|The binding target is invalid. No command will be executed.|Некоректна ціль прив’язки. Команда не виконуватиметься.|Некорректная цель привязки. Команда не будет выполняться.|Destino inválido. Nenhum comando será executado.|Neplatný cíl přiřazení. Příkaz se neprovede.|La cible du raccourci est incorrecte. Aucune commande ne sera exécutée.
settings.invalid|Invalid or incompatible configuration. Check the settings, bindings and script paths.|Некоректна або несумісна конфігурація. Перевірте налаштування, прив’язки та шляхи до скриптів.|Конфигурация повреждена или несовместима. Проверьте настройки, привязки и пути к скриптам.|Configuração inválida ou incompatível. Verifique as opções, atribuições e caminhos dos scripts.|Neplatná nebo nekompatibilní konfigurace. Zkontrolujte nastavení, přiřazení a cesty ke skriptům.|Configuration incorrecte ou incompatible. Vérifiez les paramètres, les raccourcis et les chemins des scripts.
settings.startup_confirm|Change Start with Windows to “{value}” as part of this import?|Змінити автозапуск із Windows на «{value}» під час імпорту?|Изменить автозапуск с Windows на «{value}» при импорте?|Alterar a inicialização com o Windows para “{value}” ao importar?|Změnit při importu nastavení spouštění při startu Windows na „{value}“?|Modifier le lancement au démarrage de Windows lors de l’importation ? Nouvelle valeur : « {value} ».
settings.confirm|Replace current settings and bindings? Only import trusted configurations. Gestures can run scripts.|Замінити налаштування й прив’язки? Імпортуйте лише перевірені конфігурації. Жести можуть запускати скрипти.|Заменить настройки и привязки? Импортируйте только доверенные конфигурации. Жесты могут запускать скрипты.|Substituir as configurações e atribuições? Importe apenas configurações confiáveis. Gestos podem executar scripts.|Nahradit nastavení a přiřazení? Načítejte pouze důvěryhodné konfigurace. Gesta mohou spouštět skripty.|Remplacer les paramètres et raccourcis actuels ? Importez uniquement des configurations de confiance. Les gestes peuvent lancer des scripts.
settings.imported|Configuration applied.|Конфігурацію застосовано.|Конфигурация применена.|Configuração aplicada.|Konfigurace byla použita.|Configuration appliquée.
install.environment|Checking Python and project files|Перевірка Python і файлів програми|Проверка Python и файлов программы|Verificando Python e arquivos do aplicativo|Kontrola Pythonu a souborů aplikace|Vérification de Python et des fichiers de l’application
install.packages|Installing missing dependencies and pyvirtualcam|Встановлення відсутніх залежностей і pyvirtualcam|Установка недостающих зависимостей и pyvirtualcam|Instalando dependências ausentes e pyvirtualcam|Instalace chybějících závislostí a pyvirtualcam|Installation des dépendances manquantes et de pyvirtualcam
install.check|Testing camera models, interface and icon|Перевірка моделей, інтерфейсу та піктограми|Проверка моделей, интерфейса и значка|Verificando modelos, interface e ícone|Kontrola modelů, rozhraní a ikony|Vérification des modèles, de l’interface et de l’icône
install.driver|Configuring Unity Capture for OBS (Windows may ask for administrator approval)|Налаштування Unity Capture для OBS (Windows може запитати права адміністратора)|Настройка Unity Capture для OBS (Windows может запросить права администратора)|Configurando Unity Capture para OBS (o Windows pode solicitar permissão de administrador)|Nastavení Unity Capture pro OBS (Windows může požádat o oprávnění správce)|Configuration d’Unity Capture pour OBS. Windows peut demander l’autorisation d’un administrateur.
install.failed|Setup failed|Помилка встановлення|Ошибка установки|Falha na instalação|Instalace selhala|Échec de l’installation
install.step_failed|Exit code {code}|Код завершення {code}|Код завершения {code}|Código de saída {code}|Návratový kód {code}|Code de sortie : {code}
install.missing|Missing or empty files|Відсутні або порожні файли|Отсутствующие или пустые файлы|Arquivos ausentes ou vazios|Chybějící nebo prázdné soubory|Fichiers manquants ou vides
install.backup|Moving incompatible environment to {path}|Переміщення несумісного середовища до {path}|Перенос несовместимого окружения в {path}|Movendo ambiente incompatível para {path}|Přesouvám nekompatibilní prostředí do {path}|Déplacement de l’environnement incompatible vers {path}
driver.ready|Unity Capture is already registered.|Unity Capture вже зареєстровано.|Unity Capture уже зарегистрирован.|Unity Capture já está registrado.|Unity Capture je již zaregistrován.|Unity Capture est déjà enregistré.
driver.verify|Could not verify the camera registration. Check Windows permissions and run INSTALL.bat again.|Не вдалося перевірити реєстрацію камери. Перевірте дозволи Windows і повторно запустіть INSTALL.bat.|Не удалось подтвердить регистрацию камеры. Проверьте разрешения Windows и снова запустите INSTALL.bat.|Falha ao verificar a câmera. Confira as permissões do Windows e execute INSTALL.bat novamente.|Registraci kamery se nepodařilo ověřit. Zkontrolujte oprávnění ve Windows a znovu spusťte INSTALL.bat.|Impossible de vérifier l’enregistrement de la caméra. Vérifiez les autorisations Windows et relancez INSTALL.bat.
remove.confirm|Uninstall Streamer Camera Control from this folder?|Видалити Streamer Camera Control з цієї папки?|Удалить Streamer Camera Control из этой папки?|Desinstalar o Streamer Camera Control desta pasta?|Odinstalovat Streamer Camera Control z této složky?|Désinstaller Streamer Camera Control de ce dossier ?
remove.keep|Keep settings, bindings and configuration backups? Exported files and personal scripts will be kept in either case.|Зберегти налаштування, прив’язки та резервні копії? Експортовані файли й особисті скрипти залишаться в будь-якому разі.|Сохранить настройки, привязки и резервные копии конфигурации? Экспортированные файлы и личные скрипты сохранятся в любом случае.|Manter as configurações, os atalhos de gestos e as cópias de segurança? Os arquivos exportados e os scripts pessoais serão preservados em ambos os casos.|Ponechat nastavení, přiřazení gest a zálohy konfigurace? Exportované soubory a vlastní skripty zůstanou v obou případech zachovány.|Conserver les paramètres, les raccourcis et les sauvegardes de configuration ? Les fichiers exportés et les scripts personnels seront conservés dans tous les cas.
remove.busy|Exit the application from the system tray and try again.|Закрийте програму через системний трей і повторіть спробу.|Выйдите из приложения через системный трей и повторите попытку.|Saia do aplicativo pela área de notificação e tente novamente.|Ukončete aplikaci v oznamovací oblasti a zkuste to znovu.|Quittez l’application depuis la zone de notification et réessayez.
remove.driver|Checking the application’s virtual camera|Перевірка віртуальної камери програми|Проверка виртуальной камеры приложения|Verificando a câmera virtual do aplicativo|Kontrola virtuální kamery aplikace|Vérification de la caméra virtuelle de l’application
remove.links|Removing shortcuts and startup entry|Видалення ярликів і запису автозапуску|Удаление ярлыков и записи автозапуска|Removendo atalhos e inicialização automática|Odstraňování zástupců a automatického spouštění|Suppression des raccourcis et du lancement automatique
remove.files|Removing application files and temporary data|Видалення файлів програми й тимчасових даних|Удаление файлов программы и временных данных|Removendo arquivos do aplicativo e dados temporários|Odstraňování souborů aplikace a dočasných dat|Suppression des fichiers de l’application et des données temporaires
remove.done|Streamer Camera Control has been uninstalled.|Streamer Camera Control видалено.|Streamer Camera Control удалён.|O Streamer Camera Control foi desinstalado.|Aplikace Streamer Camera Control byla odinstalována.|Streamer Camera Control a été désinstallé.
remove.saved|Your configuration was kept in {path}.|Вашу конфігурацію збережено в {path}.|Конфигурация сохранена в {path}.|A configuração foi mantida em {path}.|Konfigurace byla ponechána ve složce {path}.|Votre configuration est conservée dans {path}.
remove.shared|Shared or pre-existing components were kept.|Спільні або наявні раніше компоненти збережено.|Общие и ранее установленные компоненты сохранены.|Os componentes compartilhados ou preexistentes foram mantidos.|Sdílené nebo dříve nainstalované součásti byly zachovány.|Les composants partagés ou préexistants ont été conservés.
remove.failed|Uninstallation incomplete. Close programs using the camera and try again.|Видалення не завершено. Закрийте програми, що використовують камеру, і повторіть спробу.|Удаление не завершено. Закройте программы, использующие камеру, и повторите попытку.|Desinstalação incompleta. Feche os programas que usam a câmera e tente novamente.|Odinstalace nebyla dokončena. Zavřete programy používající kameru a zkuste to znovu.|Désinstallation incomplète. Fermez les programmes qui utilisent la caméra et réessayez.
"""

CATALOGS={lang:{} for lang in LANGUAGES}
for line in _SOURCE.strip().splitlines():
    key,*values=line.split("|")
    if len(values)!=len(LANGUAGES) or not all(values) or key in CATALOGS["en"]:
        raise RuntimeError(f"Bad translation row: {key}")
    for lang,value in zip(LANGUAGES,values):
        CATALOGS[lang][key]=value

LANGUAGE_NAMES={"en":"English","uk":"Українська","ru":"Русский","pt":"Português","cs":"Čeština","fr":"Français"}

def tr(lang,key,**kwargs):
    mapping=CATALOGS.get(lang,CATALOGS["en"])
    return mapping[key].format(**kwargs)

def translate_binding(lang,key):
    if ":" not in key:
        return tr(lang,"action.script")
    side,gesture=key.split(":",1)
    return f"{tr(lang,'hand.'+side)} · {tr(lang,'gesture.'+gesture)}"
