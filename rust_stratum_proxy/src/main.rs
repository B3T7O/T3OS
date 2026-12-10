use tokio::net::{TcpListener, TcpStream};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::sync::RwLock;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::error::Error;
use std::collections::HashMap;
use std::time::{SystemTime, UNIX_EPOCH, Instant, Duration};
use serde_json::Value;
use std::fs::OpenOptions;
use std::io::Write;

const LISTEN_ADDR: &str = "0.0.0.0:3333";
const POOL_ADDR: &str = "solo.ckpool.org:3333";

// 🛡️ Escudo: true = MONITOR (reenvía todo, verifica en segundo plano y alarma)
//           false = BLOQUEADOR (modo antiguo, evidencia 2026-12-10: bloqueaba bloques legitimos)
const SHIELD_FAIL_OPEN: bool = true;
const POLL_SECS: u64 = 15;              // sondeo de prevhash en segundo plano
const MEMPOOL_TIMEOUT_MS: u64 = 3000;   // ninguna llamada a mempool puede colgar la tuberia

const EVENTS_PATH: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../logs/proxy_events.jsonl");

type Pendientes = Arc<std::sync::Mutex<HashMap<u64, Instant>>>;
type ArchivoEventos = Arc<std::sync::Mutex<std::fs::File>>;

fn ahora_ms() -> u128 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_millis()).unwrap_or(0)
}

fn log_evento(f: &ArchivoEventos, evento: &str, campos: Value) {
    let mut obj = serde_json::json!({ "ts_ms": ahora_ms(), "event": evento });
    if let (Some(a), Some(b)) = (obj.as_object_mut(), campos.as_object()) {
        for (k, v) in b { a.insert(k.clone(), v.clone()); }
    }
    if let Ok(mut archivo) = f.lock() {
        let _ = writeln!(archivo, "{}", obj);
        let _ = archivo.flush();
    }
}

fn abrir_eventos() -> ArchivoEventos {
    let archivo = OpenOptions::new().create(true).append(true)
        .open(EVENTS_PATH).expect("No se pudo abrir proxy_events.jsonl");
    Arc::new(std::sync::Mutex::new(archivo))
}

fn invertir_hex(hex: &str) -> String {
    let chars: Vec<char> = hex.chars().collect();
    chars.chunks(8).rev().flatten().collect()
}

fn cliente_mempool() -> reqwest::Client {
    reqwest::Client::builder()
        .timeout(Duration::from_millis(MEMPOOL_TIMEOUT_MS))
        .build().unwrap_or_else(|_| reqwest::Client::new())
}

async fn obtener_prevhash_red() -> Result<String, Box<dyn Error + Send + Sync>> {
    let client = cliente_mempool();
    let height = client.get("https://mempool.space/api/blocks/tip/height")
        .send().await?.text().await?;
    let block_hash = client.get(&format!("https://mempool.space/api/block-height/{}", height.trim()))
        .send().await?.text().await?;
    let block_hash = block_hash.trim().to_string();
    if block_hash.len() == 64 && block_hash.chars().all(|c| c.is_ascii_hexdigit()) {
        Ok(block_hash)
    } else {
        Err(format!("Respuesta inválida de mempool: '{}'", block_hash).into())
    }
}

// Re-consulta que actualiza el cache y emite block_transition si el hash cambio
async fn verificar_y_actualizar(
    prevhash_red: &Arc<RwLock<String>>,
    eventos: &ArchivoEventos,
) -> Option<String> {
    match obtener_prevhash_red().await {
        Ok(fresh) => {
            let mut lock = prevhash_red.write().await;
            if !lock.is_empty() && *lock != fresh {
                log_evento(eventos, "block_transition",
                    serde_json::json!({ "viejo": *lock, "nuevo": fresh }));
                println!("🧱 Transición de bloque: {}", fresh);
            }
            *lock = fresh.clone();
            Some(fresh)
        }
        Err(e) => {
            eprintln!("⚠️ mempool: {}", e);
            None
        }
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let prevhash_red = Arc::new(RwLock::new(String::new()));
    let eventos = abrir_eventos();
    let pendientes: Pendientes = Arc::new(std::sync::Mutex::new(HashMap::new()));
    let verificando = Arc::new(AtomicBool::new(false));

    // Sondeo periódico: cache fresco = menos mismatches = menos sorpresas
    let ph_bg = Arc::clone(&prevhash_red);
    let ev_bg = Arc::clone(&eventos);
    tokio::spawn(async move {
        loop {
            verificar_y_actualizar(&ph_bg, &ev_bg).await;
            tokio::time::sleep(Duration::from_secs(POLL_SECS)).await;
        }
    });

    let listener = TcpListener::bind(LISTEN_ADDR).await?;
    println!("🦀 Rust Proxy v3 (escudo {}) escuchando en {}", 
        if SHIELD_FAIL_OPEN {"MONITOR"} else {"BLOQUEADOR"}, LISTEN_ADDR);
    println!("🔗 Redirigiendo a {} | 🌊 Eventos -> {}", POOL_ADDR, EVENTS_PATH);

    loop {
        let (client_socket, client_addr) = listener.accept().await?;
        println!("📥 Conexión de: {}", client_addr);
        let ph = Arc::clone(&prevhash_red);
        let ev = Arc::clone(&eventos);
        let pd = Arc::clone(&pendientes);
        let vf = Arc::clone(&verificando);
        tokio::spawn(async move {
            if let Err(e) = manejar_conexion(client_socket, ph, ev, pd, vf).await {
                eprintln!("Error en conexión: {}", e);
            }
        });
    }
}

async fn manejar_conexion(
    client: TcpStream,
    prevhash_red: Arc<RwLock<String>>,
    eventos: ArchivoEventos,
    pendientes: Pendientes,
    verificando: Arc<AtomicBool>,
) -> Result<(), Box<dyn Error + Send + Sync>> {
    let pool = TcpStream::connect(POOL_ADDR).await?;
    let (client_read, mut client_write) = client.into_split();
    let (pool_read, mut pool_write) = pool.into_split();
    let mut client_reader = BufReader::new(client_read);
    let mut pool_reader = BufReader::new(pool_read);

    // ---------- Cliente -> Pool (shares que entran a la tubería) ----------
    let ev_c2p = Arc::clone(&eventos);
    let pd_c2p = Arc::clone(&pendientes);
    tokio::spawn(async move {
        let mut line = String::new();
        while let Ok(n) = client_reader.read_line(&mut line).await {
            if n == 0 { break; }
            if let Ok(json) = serde_json::from_str::<Value>(&line) {
                if json.get("method").and_then(|m| m.as_str()) == Some("mining.submit") {
                    let id = json.get("id").and_then(|i| i.as_u64()).unwrap_or(0);
                    let job_id = json.pointer("/params/1").and_then(|j| j.as_str())
                        .unwrap_or("?").to_string();
                    {
                        let mut p = pd_c2p.lock().unwrap();
                        if p.len() > 10_000 { p.clear(); }
                        p.insert(id, Instant::now());
                    }
                    log_evento(&ev_c2p, "share_submit", serde_json::json!({
                        "id": id, "job_id": job_id
                    }));
                }
            }
            let _ = pool_write.write_all(line.as_bytes()).await;
            line.clear();
        }
    });

    // ---------- Pool -> Cliente (validación SIN tocar el camino caliente) ----------
    let mut line = String::new();
    while let Ok(n) = pool_reader.read_line(&mut line).await {
        if n == 0 { break; }

        if let Ok(json) = serde_json::from_str::<Value>(&line) {
            let metodo = json.get("method").and_then(|m| m.as_str()).map(|s| s.to_string());

            match metodo.as_deref() {
                Some("mining.notify") => {
                    let mut prevhash_mismatch = false;
                    if let Some(params) = json.get("params").and_then(|p| p.as_array()) {
                        if let Some(prevhash) = params.get(1).and_then(|p| p.as_str()) {
                            let job_id = params.get(0).and_then(|j| j.as_str())
                                .unwrap_or("?").to_string();
                            let cache = prevhash_red.read().await.clone();
                            let esperado = if cache.is_empty() { String::new() }
                                           else { invertir_hex(&cache) };
                            let mismatch = !esperado.is_empty() && prevhash != esperado;
                            prevhash_mismatch = mismatch;

                            if mismatch {
                                if SHIELD_FAIL_OPEN {
                                    // MONITOR: reenvía YA, verifica en segundo plano
                                    println!("🛡️ prevhash no verificado (reenviado): {}", prevhash);
                                    if !verificando.swap(true, Ordering::Relaxed) {
                                        let ph2 = Arc::clone(&prevhash_red);
                                        let ev2 = Arc::clone(&eventos);
                                        let vf2 = Arc::clone(&verificando);
                                        tokio::spawn(async move {
                                            verificar_y_actualizar(&ph2, &ev2).await;
                                            vf2.store(false, Ordering::Relaxed);
                                        });
                                    }
                                } else {
                                    // BLOQUEADOR: re-consulta acotada por timeout (3 s máx)
                                    let fresh = verificar_y_actualizar(&prevhash_red, &eventos).await;
                                    let esperado2 = fresh.map(|f| invertir_hex(&f));
                                    if esperado2.as_deref() != Some(prevhash) {
                                        println!("🚨 TRABAJO FALSO BLOQUEADO: {}", prevhash);
                                        log_evento(&eventos, "job_notify", serde_json::json!({
                                            "job_id": job_id, "bloqueado": true
                                        }));
                                        line.clear();
                                        continue;
                                    }
                                }
                            }
                            log_evento(&eventos, "job_notify", serde_json::json!({
                                "job_id": job_id, "bloqueado": false,
                                "prevhash_mismatch": prevhash_mismatch
                            }));
                        }
                    }
                }
                None => {
                    // Respuesta del pool: resultado de un share
                    if let Some(id) = json.get("id").and_then(|i| i.as_u64()) {
                        let t0 = pendientes.lock().unwrap().remove(&id);
                        if let Some(t0) = t0 {
                            let latency_ms = t0.elapsed().as_secs_f64() * 1000.0;
                            let aceptado = json.get("result")
                                .map(|r| r.as_bool() == Some(true)).unwrap_or(false);
                            let mut campos = serde_json::json!({
                                "id": id, "latency_ms": latency_ms, "accepted": aceptado
                            });
                            if !aceptado {
                                // Log crudo: nunca más perdemos la razón del rechazo
                                campos["raw"] = Value::String(line.trim().to_string());
                            }
                            log_evento(&eventos, "share_result", campos);
                        }
                    }
                }
                _ => {}
            }
        }

        let _ = client_write.write_all(line.as_bytes()).await;
        line.clear();
    }
    Ok(())
}
