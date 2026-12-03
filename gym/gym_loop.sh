#!/bin/bash
echo "🏋️‍♂️ ENTRENADOR DEL GIMNASIO INICIADO. Ciclos de 5 minutos."
while true; do
    python3 gym/data_fusion.py >> gym/data/gym_feed.log 2>&1
    sleep 300
done
