# Precios de cierre

`precios.json` guarda los cierres diarios del último año de 97 productos de las bolsas de Colombia, Estados Unidos y Londres. Se pone al día solo cada día hábil.

- `d`: los días.
- `s`: por cada producto, un cierre por día, en el mismo orden (vacío si ese día no hubo). En pesos los de la Bolsa de Colombia, en dólares los demás. Ajustados por dividendos.
- `hecho`: cuándo se actualizó (UTC).

`inflacion.json` guarda la inflación anual de Colombia (IPC, total nacional): `a`, la de cada año cerrado, y `u`, la del último mes publicado. Sale del anexo que publica el DANE y se revisa cada día.

Los precios vienen de Yahoo Finance, sin garantía. No es una recomendación de inversión.
