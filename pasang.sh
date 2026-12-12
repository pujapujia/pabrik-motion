#!/bin/bash
# Pasang / update Pabrik Motion di VPS (Ubuntu/Debian, root).
#   Pasang pertama : bash pasang.sh
#   Update kode    : bash pasang.sh --update   (dipanggil juga oleh tombol 🔄 Update di Telegram)
set -e
cd "$(dirname "$0")"; DIR=$(pwd)
UPDATE=0; [ "$1" = "--update" ] && UPDATE=1
[ -f .env ] && set -a && . ./.env && set +a
SVC=pabrik-motion

git_pull() {
  if [ -n "$GITHUB_TOKEN" ]; then
    git -c http.extraHeader="Authorization: Basic $(printf 'x:%s' "$GITHUB_TOKEN" | base64 -w0)" pull --ff-only
  else
    git pull --ff-only
  fi
}

fonts() {
  echo "== font (Google Fonts, lisensi OFL)"
  FD=/usr/share/fonts/truetype/pabrik; mkdir -p $FD
  G=https://github.com/google/fonts/raw/main
  for f in \
    ofl/anton/Anton-Regular.ttf "ofl/dmsans/DMSans%5Bopsz%2Cwght%5D.ttf" "ofl/montserrat/Montserrat%5Bwght%5D.ttf" \
    "ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf" ofl/poppins/Poppins-Bold.ttf ofl/poppins/Poppins-Regular.ttf ofl/poppins/Poppins-ExtraBold.ttf \
    ofl/archivoblack/ArchivoBlack-Regular.ttf "ofl/roboto/Roboto%5Bwdth%2Cwght%5D.ttf" ofl/bebasneue/BebasNeue-Regular.ttf \
    ofl/silkscreen/Silkscreen-Regular.ttf ofl/silkscreen/Silkscreen-Bold.ttf ofl/spacemono/SpaceMono-Regular.ttf ofl/spacemono/SpaceMono-Bold.ttf \
    "ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf" "ofl/lora/Lora%5Bwght%5D.ttf" "ofl/caveat/Caveat%5Bwght%5D.ttf" "ofl/nunito/Nunito%5Bwght%5D.ttf" \
    "ofl/oswald/Oswald%5Bwght%5D.ttf" "ofl/sourcesans3/SourceSans3%5Bwght%5D.ttf" "ofl/fredoka/Fredoka%5Bwdth%2Cwght%5D.ttf" \
    ofl/firasans/FiraSans-Bold.ttf ofl/firasans/FiraSans-Regular.ttf ofl/crimsontext/CrimsonText-Bold.ttf ofl/crimsontext/CrimsonText-Regular.ttf ; do
    name=$(basename "$f" | sed 's/%5B/[/g; s/%5D/]/g; s/%2C/,/g')
    [ -s "$FD/$name" ] || curl -fsSL -o "$FD/$name" "$G/$f" || { rm -f "$FD/$name"; echo "   (lewati $name)"; }
  done
  fc-cache -f >/dev/null
  echo "   terpasang: $(ls $FD | wc -l) file font (yang gagal otomatis tidak dipakai Kartu Gaya)"
}

isi_foto() {
  # fill the photo store in the background (own systemd unit so a bot restart does not stop it); safe to re-run
  mkdir -p data/aset
  systemd-run --unit=pm-fotobank --collect -p WorkingDirectory=$DIR $DIR/.venv/bin/python -m engine.foto --bank >/dev/null 2>&1 \
    && echo "   gudang foto diisi di belakang (lihat: journalctl -u pm-fotobank -f)" || echo "   (pengisian gudang foto sudah berjalan)"
}

mesin_arsip() {
  # gaya "Arsip Sinematik": Node.js 20+, pustaka Chrome, Remotion (+ Chrome headless), font & efek suara
  set +e
  echo "== mesin Arsip Sinematik"
  MAJ=$(node -v 2>/dev/null | sed 's/v\([0-9]*\).*/\1/')
  if [ -z "$MAJ" ] || [ "$MAJ" -lt 20 ]; then
    echo "   pasang Node.js 22"
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - >/dev/null 2>&1
    apt-get install -y -qq nodejs >/dev/null
  fi
  apt-get install -y -qq libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 \
    libxrandr2 libgbm1 libpango-1.0-0 libcairo2 >/dev/null 2>&1
  apt-get install -y -qq libasound2t64 >/dev/null 2>&1 || apt-get install -y -qq libasound2 >/dev/null 2>&1
  if ! swapon --show | grep -q .; then
    echo "   swap 4 GB (Chrome butuh memori)"
    fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile \
      && (grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab)
  fi
  .venv/bin/python -m pip install -q --no-cache-dir "rembg>=2.0.60" "onnxruntime>=1.18"
  cd "$DIR/remotion" && npm install --no-audit --no-fund --loglevel=error && npx remotion browser ensure >/dev/null
  OK=$?
  cd "$DIR" && .venv/bin/python -m engine.arsip.siapkan >/dev/null
  if [ $OK = 0 ] && [ -d remotion/node_modules/@remotion ]; then date > remotion/.siap; echo "   Arsip Sinematik siap"; else rm -f remotion/.siap; echo "   (mesin Arsip gagal, dicoba lagi nanti)"; fi
  set -e
}

arsip_latar() {
  systemd-run --unit=pm-arsip --collect -p WorkingDirectory=$DIR bash $DIR/pasang.sh --arsip >/dev/null 2>&1 \
    && echo "   mesin Arsip Sinematik dipasang di belakang ±5 menit (lihat: journalctl -u pm-arsip -f)" || echo "   (pemasangan mesin Arsip sudah berjalan)"
}

if [ "$1" = "--arsip" ]; then mesin_arsip; exit 0; fi

if [ $UPDATE = 1 ]; then
  echo "== git pull"; git_pull
  echo "== dependensi"; .venv/bin/python -m pip install -q --no-cache-dir -r requirements.txt
  echo "== aset gambar (peta, ilustrasi, bendera)"; .venv/bin/python -m engine.aset || echo "   (aset gagal diunduh; dicoba lagi saat dipakai)"
  echo "== gudang foto asli"; isi_foto
  echo "== mesin Arsip Sinematik"; arsip_latar
  echo "== selesai: $(git log -1 --format='%h %s')"
  exit 0
fi

echo "== paket sistem"
apt-get update -qq
apt-get install -y -qq ffmpeg git curl ca-certificates fontconfig libcairo2 python3-venv python3-pip fonts-dejavu-core >/dev/null
fonts

echo "== Python"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -q -U pip
.venv/bin/python -m pip install -q --no-cache-dir -r requirements.txt

echo "== model Whisper (${WHISPER_MODEL:-small}) untuk suara yang diupload"
mkdir -p models/whisper data/musik
.venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('${WHISPER_MODEL:-small}', device='cpu', compute_type='int8', download_root='models/whisper'); print('   Whisper siap')" \
  || echo "   (gagal unduh sekarang; akan dicoba lagi saat pertama dipakai)"

echo "== aset gambar gratis (peta Natural Earth, ilustrasi Fluent Emoji, bendera)"
.venv/bin/python -m engine.aset || echo "   (gagal unduh sekarang; akan dicoba lagi saat pertama dipakai)"
echo "== gudang foto asli (hewan, monumen, kendaraan, tempat; bebas copyright)"
isi_foto
mesin_arsip

echo "== pengaturan bot (.env)"
if [ ! -f .env ]; then
  cp .env.example .env
  read -rp "Token bot Telegram (dari @BotFather): " TT
  read -rp "ID Telegram kamu (angka, dari @userinfobot): " OID
  GT="$GITHUB_TOKEN"; [ -z "$GT" ] && read -rp "GitHub token untuk tombol Update (Enter untuk lewati): " GT
  sed -i "s|^TELEGRAM_TOKEN=.*|TELEGRAM_TOKEN=$TT|; s|^OWNER_ID=.*|OWNER_ID=$OID|; s|^GITHUB_TOKEN=.*|GITHUB_TOKEN=$GT|" .env
  chmod 600 .env
fi

echo "== Claude Code"
if ! command -v claude >/dev/null && [ ! -x "$HOME/.local/bin/claude" ]; then
  echo "   Claude Code belum ada. Pasang: curl -fsSL https://claude.ai/install.sh | bash   lalu jalankan 'claude' sekali untuk login."
fi

echo "== layanan systemd ($SVC)"
cat > /etc/systemd/system/$SVC.service <<EOF
[Unit]
Description=Pabrik Motion (bot Telegram)
After=network-online.target
[Service]
WorkingDirectory=$DIR
EnvironmentFile=$DIR/.env
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=$DIR/.venv/bin/python -m bot.main
Restart=always
RestartSec=3
OOMPolicy=continue
OOMScoreAdjust=-500
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now $SVC >/dev/null
systemctl restart $SVC
echo "== SELESAI. Buka bot Telegram-mu dan ketik /start"
echo "   Log: journalctl -u $SVC -f"
