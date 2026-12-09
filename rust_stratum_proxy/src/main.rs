use tokio::net::{TcpListener, TcpStream};
use tokio::io::{copy_bidirectional, AsyncWriteExt};
use std::error::Error;

const LISTEN_ADDR: &str = "0.0.0.0:3333";
const TARGET_ADDR: &str = "solo.ckpool.org:3333";

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let listener = TcpListener::bind(LISTEN_ADDR).await?;
    println!("🦀 Rust Proxy escuchando en {}", LISTEN_ADDR);
    println!("🔗 Redirigiendo a {}", TARGET_ADDR);

    loop {
        let (mut client_socket, client_addr) = listener.accept().await?;
        println!("📥 Nueva conexión de: {}", client_addr);

        tokio::spawn(async move {
            match TcpStream::connect(TARGET_ADDR).await {
                Ok(mut target_socket) => {
                    // Copia bidireccional asíncrona sin bloqueos
                    if let Err(e) = copy_bidirectional(&mut client_socket, &mut target_socket).await {
                        eprintln!("Error en copia bidireccional: {}", e);
                    }
                }
                Err(e) => {
                    eprintln!("Error conectando al pool: {}", e);
                    let _ = client_socket.write_all(b"HTTP/1.1 502 Bad Gateway\r\n\r\n").await;
                }
            }
        });
    }
}
