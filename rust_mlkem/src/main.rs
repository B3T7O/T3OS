use pqcrypto_mlkem::mlkem1024::*;
use pqcrypto_traits::kem::{PublicKey, SecretKey, SharedSecret, Ciphertext};
use serde::Serialize;

#[derive(Serialize)]
struct MlKemOutput {
    public_key: String,
    secret_key: String,
    ciphertext: String,
    shared_secret_alice: String,
    shared_secret_bob: String,
    success: bool,
}

fn main() {
    // 1. Generar par de claves (Alice)
    let (pk, sk) = keypair();
    
    // 2. Alice encapsula un secreto usando la clave pública de Bob (o viceversa)
    // En este caso, Alice usa la clave pública para generar un secreto compartido y un ciphertext.
    let (ss_alice, ct) = encapsulate(&pk);
    
    // 3. Bob recibe el ciphertext y usa su clave secreta para decapsular (obtener el mismo secreto)
    let ss_bob = decapsulate(&ct, &sk);
    
    // Verificar que ambos secretos coinciden
    let success = ss_alice.as_bytes() == ss_bob.as_bytes();
    
    let output = MlKemOutput {
        public_key: hex::encode(pk.as_bytes()),
        secret_key: hex::encode(sk.as_bytes()),
        ciphertext: hex::encode(ct.as_bytes()),
        shared_secret_alice: hex::encode(ss_alice.as_bytes()),
        shared_secret_bob: hex::encode(ss_bob.as_bytes()),
        success,
    };
    
    // Imprimir JSON para que Python lo lea
    println!("{}", serde_json::to_string_pretty(&output).unwrap());
}
