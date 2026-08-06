const net = require('net');
const { spawn } = require('child_process');
const fs = require('fs');

const PORT = 8586;
const BIND_ADDR = '192.168.225.1';
const LOG_PATH = '/data/misc/avilon/nodejs_405uart/snr_log.csv';

// CSV header: SAP-side schema. RB5 will prepend host_timestamp and append GPS fields.
const CSV_HEADER = 'timestamp,conn_type,mac,rssi,snr,txrate,channel,chanbw';

// Qualcomm-specific narrow-band mode reported by `cfg80211tool ath0 get_chanbw`.
// Output line looks like: "ath0    get_chanbw:2"
//   0 → 20 MHz   1 → 10 MHz   2 → 5 MHz
const CHANBW_MAP = { '0': '20', '1': '10', '2': '5' };
let cachedChanbw = '';

function pollChanbw() {
  const child = spawn('cfg80211tool', ['ath0', 'get_chanbw']);
  let out = '';
  child.stdout.on('data', (d) => { out += d.toString(); });
  child.on('error', () => {});
  child.on('close', () => {
    const m = out.match(/get_chanbw\s*[:=]\s*(\d+)/);
    if (m) cachedChanbw = CHANBW_MAP[m[1]] ?? m[1];
  });
}

// conn_type values:
//   0 = AP not up        (ath0 interface missing)
//   1 = AP up, STA not associated
//   2 = AP up, STA associated (data row will have mac/rssi/snr/txrate)

// Extract MAC, RSSI, SNR, TX rate, Channel from `wlanconfig ath0 list`.
const AWK = "wlanconfig ath0 list | awk 'NR>1 && $1 ~ /^[0-9a-f:]+$/ && $20 ~ /^[0-9:]+$/ {mac=$1;chan=$3;rssi=$6;txrate=$4} /^[[:space:]]*SNR[[:space:]]*:/ {print mac\",\"rssi\",\"$3\",\"txrate\",\"chan}'";

let clientSocket = null;

// Ensure log file exists with header.
function ensureHeader() {
  fs.stat(LOG_PATH, (err) => {
    if (err && err.code === 'ENOENT') {
      fs.writeFile(LOG_PATH, CSV_HEADER + '\n', (werr) => {
        if (werr) console.error('[LOG HEADER ERROR]', werr.message);
      });
    }
  });
}

const server = net.createServer((socket) => {
  console.log(`[TCP] Client connected from ${socket.remoteAddress}:${socket.remotePort}`);
  if (clientSocket && !clientSocket.destroyed) {
    console.log('[TCP] Replacing previous client');
    clientSocket.destroy();
  }
  clientSocket = socket;
  // Send header to new client so they can parse CSV without prior knowledge.
  socket.write(CSV_HEADER + '\n');

  socket.on('end', () => {
    console.log('[TCP] Client disconnected');
    if (clientSocket === socket) clientSocket = null;
  });
  socket.on('error', (err) => {
    console.error('[TCP ERROR]', err.message);
    if (clientSocket === socket) clientSocket = null;
  });
});

server.listen(PORT, BIND_ADDR, () => {
  console.log(`[SERVER] Listening on ${BIND_ADDR}:${PORT}`);
  ensureHeader();
});

function emit(line) {
  const full = line + '\n';
  process.stdout.write(`[SEND] ${full}`);
  if (clientSocket && !clientSocket.destroyed) {
    clientSocket.write(full);
  }
  fs.appendFile(LOG_PATH, full, (err) => {
    if (err) console.error('[LOG ERROR]', err.message);
  });
}

function collectStats() {
  const timestamp = new Date().toISOString().replace('T', ' ').substring(0, 19);
  const bw = cachedChanbw;

  // AP state = does ath0 exist as a netdev?
  fs.access('/sys/class/net/ath0', (err) => {
    if (err) {
      emit(`${timestamp},0,,,,,,${bw}`);
      return;
    }
    const child = spawn('sh', ['-c', AWK]);
    let out = '';
    child.stdout.on('data', (d) => { out += d.toString(); });
    child.stderr.on('data', (d) => console.error('[AWK STDERR]', d.toString().trim()));
    child.on('error', (e) => console.error('[AWK ERROR]', e.message));
    child.on('close', () => {
      const payload = out.trim();
      if (!payload) {
        emit(`${timestamp},1,,,,,,${bw}`);
        return;
      }
      // One row per associated station. Row = "mac,rssi,snr,txrate,channel"
      payload.split('\n').forEach((row) => {
        emit(`${timestamp},2,${row},${bw}`);
      });
    });
  });
}

setInterval(collectStats, 1000);
setInterval(pollChanbw, 1000);
pollChanbw();
