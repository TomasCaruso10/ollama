# Renovar una propuesta privada antes de Enter

## Qué se mide

Un texto ya redactado, aún no enviado, habilita preparación privada, nunca clics ni teclas. Si el JPEG ya no coincide, hay que retirar el trabajo especulativo. Se estudia si es útil preparar el mismo pedido por segunda vez ante una nueva vista estable sin exigir otra tecla. No importa qué dígito o aplicación aparece; se compara el JPEG completo por su SHA. También puede cambiar por un cursor.

- Opción de la estación de trabajo `--renew-draft` con un adaptador reserve, fuera de la instalación habitual. Sin ella no hay segundo intento.
- Tras un cambio de imagen sin cambiar de revisión de texto, se permite **un** pedido nuevo con otro id, solamente si la vista actual fue idéntica durante 320 ms y cuatro muestras como mínimo. Una separación de más de 280 ms reinicia el recuento. Ventana máxima de tres segundos desde el cambio. Se espera el comprobante de descarte antes de volver a pedir. Pérdida de conexión, hueco de transporte o edición cancelan la renovación pendiente. Se mantienen todas las condiciones de estabilidad y autorización de la reserva original. Una vuelta A → B → A no resucita la primera reserva.
- La confirmación requiere el siguiente mensaje de texto, coincidencia íntegra del contenido y de las vistas desde la preparación vigente, contexto idéntico y permiso local. No publicar una propuesta provisoria si algo difiere. Si el texto se corrige al confirmar, la petición definitiva se calcula de nuevo. Detenerse sin Enter no admite entradas físicas.

## Diseño antes de correr

Huella `c287e4e9a76025cf6b37f40707c1443b004ce65b5ab63c486c1e28537a649939`. Referencias nuevas con cuatro dígitos. Una nota visible en la izquierda, otra vacía en la derecha. Cambia solo la fuente externa, no el foco del modelo. En cada lote de ocho: tres cambios sostenidos, uno estable, una reversión rápida, otra posterior al tiempo de estabilización, una corrección de texto al confirmar y una pausa sin confirmar. Se confirma o retira a partir de 4,50 s. No se suministra el número al modelo por texto. No se interviene en la nota de destino desde el ensayo.

Orden AB y CD: A delta once (referencia), B delta renew (con renovación), C dique renew, D dique once. Mismo ejecutable realtime24; el modelo se reinicia por grupo y se reinicia la conversación por caso. Comparar el resultado guardado y la latencia Enter → primera acción real, no todos los movimientos. Cuando falta esa acción contar el caso, sin asignar cero segundos. Comparar las páginas visualizadas, los JPEG inicial y anterior a confirmar, y la primera acción literal. No mezclar una propuesta publicada con la exactitud de lo que contiene ni interpretar una reducción de latencia como mejora semántica. El informe conserva las excepciones, incluye las pruebas sin señal y no da un crédito de guardado al mensaje no confirmado.

## Reproducir

Desde experiments/realtime en Ubuntu: `python3 desktop_redraft.py freeze`. Definiciones de U, M, P, LAB, requisitos y aislamiento en OPERAR.md. Cambiar el identificador y el grupo según el orden fijado. No reutilizar directorios ya creados.

```sh
python3 -u desktop_redraft.py "$LAB/xmasRedraftA" "$U" "$M" delta once
# Mac, en la raíz de compilación
caffeinate -i python3 -u experiments/realtime/desktop_node.py "$U" "$P" realtime24 xmasRedraftA reserve
# Ubuntu, al terminar. Usar AB o CD como segundo argumento para auditar solo un par.
python3 desktop_redraft_check.py "$LAB"
```

## Segundo control: la ruta del motor con plantilla de chat

Tras observar en el grupo A siete límites de pasos en siete tareas confirmadas, se fijó el mismo diseño para el modo reserve-minimal. Cambian tanto el esfuerzo de generación como la plantilla y el protocolo de salida respecto del modo reserve sin sufijo. No atribuir la diferencia al esfuerzo aisladamente. La comparación principal sigue siendo con renovación o sin ella **dentro de cada pareja**. No se ajustan estímulos ni resultados esperados. Huella `55b7cd0a56c85f82bf652a0ed19a7f076eb3cc1aa325ea414ff0362aaf702211` derivada de las entradas anteriores reemplazando solamente el modo. E/F corresponden a A/B y G/H a C/D. Orden EF y luego GH. En caso de corte se informa cada par íntegro y no se completa con resultados de otro modelo.

Para repetir agregar `reserve-minimal` como último argumento en Ubuntu y usarlo en vez de `reserve` en la Mac. Ejemplo: `python3 -u desktop_redraft.py "$LAB/xmasRedraftE" "$U" "$M" delta once reserve-minimal`. Verificar `python3 desktop_redraft.py freeze reserve-minimal` antes de la conexión y usar `python3 desktop_redraft_check.py "$LAB" EFGH` para ambas parejas, o EF y GH por separado.

## Relojes posteriores al ensayo

El tiempo hasta el primer gesto no mide la resolución de la tarea. Desde experiments/realtime, ejecutar el bloque con el directorio de registros en LAB y con ABCD o EFGH como último argumento. La métrica save_key es el último Ctrl+S ejecutado, **no** una fecha de persistencia; se usa el último evento de la combinación según el actuador. La métrica elapsed llega al cierre de la escena, con o sin éxito, incluido el retardo de comprobación. La unidad de latency_ms es milisegundos; las otras dos son segundos. La última columna es la mediana de diferencias pareadas, no la diferencia de medianas. En cada línea se cuentan exclusivamente parejas que tengan las dos marcas. El conteo de archivos correctos es independiente y se calcula sobre todos los pedidos confirmados.

```sh
python3 - "$LAB" ABCD <<'PY'
import hashlib,json,statistics,sys
from pathlib import Path
from desktop_redraft_check import read
from desktop_response_clock import span
from desktop_audit import ensure
root=Path(sys.argv[1])
group=sys.argv[2]
ordered={'ABCD':['AB','DC'],'EFGH':['EF','HG'],'EF':['EF'],'GH':['HG']}[group]
def measure(key):
    for trial in read(root,key):
        raw=(root/('xmasRedraft'+key)/trial['name']/'events.jsonl').read_bytes()
        ensure(hashlib.sha256(raw).hexdigest()==trial['proof'],'changed log')
        events=[json.loads(x) for x in raw.splitlines()]
        edits=[p for _,k,p in events if k=='input']
        ctrl={p['id'] for _,k,p in events if k=='execute' and p['op']=='KEY'
              and p['args']==['Control_L','s']}
        saves=[p['last_press'] for _,k,p in events if k=='executed'
               and p['id'] in ctrl and p.get('physical_events')]
        if trial['kind']=='stop':
            ensure(not saves and trial['latency_ms'] is None,'stop sent a key')
        else:
            ensure(edits[-1]['kind']=='commit' and events[-1][1]=='end','not closed')
            origin=edits[-1]['received']
            ctrl_time=span(origin,saves[-1]) if saves else None
            finish=span(origin,events[-1][0])
            if ctrl_time is not None:
                ensure(trial['latency_ms']/1000<=ctrl_time+1e-5<=finish+1e-5,'wrong clocks')
            yield dict(trial,save_key=ctrl_time,elapsed=finish)
pairs=[ab for a,b in ordered for ab in zip(measure(a),measure(b),strict=True)]
for name in ['all','shift','revert','correct','twice','still']:
    batch=[(a,b) for a,b in pairs if a['kind']==name or name=='all']
    ensure(all(a['kind']==b['kind'] and a['goal']==b['goal'] for a,b in batch),'mismatch')
    print(name,len(batch),'saved',*[sum(r[i]['saved'] for r in batch) for i in [0,1]],
          'DONE',*[sum(r[i]['end']=='done' for r in batch) for i in [0,1]])
    for metric in ['latency_ms','save_key','elapsed']:
        observed=[(a[metric],b[metric]) for a,b in batch if None not in (a[metric],b[metric])]
        if observed:
            print(metric,len(observed),*[round(statistics.median(x),3)
                  for x in zip(*observed)],'pairs_d',round(statistics.median(b-a for a,b in observed),3))
PY
```

## Superposición con el motor local

Control adicional sobre el primer gesto de cada nota confirmada. Examina únicamente contadores del motor, no el discurso interno del modelo. `wall` son segundos entre la recepción local de Enter y la llegada de la respuesta. `full`, `pre` y `generate` son tiempo total, preparación y evaluación de salida registrados por el motor para esa misma respuesta. No son cronómetros GPU. `lead` es la resta entre las **duraciones** full y wall, no compara relojes absolutos entre los equipos. Un valor positivo indica trabajo que excede el tiempo posterior a Enter, no tiempo ahorrado contra el control. El tiempo de ida y vuelta, la cola y el retiro de propuestas anteriores pueden influir. Una solicitud retirada no tiene por qué informar coste.

```sh
python3 - "$LAB" EFGH <<'PY'
from desktop_costs import measured
from desktop_redraft_check import read
from desktop_audit import ensure
from pathlib import Path
import json,sys,hashlib,statistics
base=Path(sys.argv[1])
def firsts(k):
    for item in read(base,k):
        if item['kind']=='stop':continue
        raw=(base/('xmasRedraft'+k)/item['name']/'events.jsonl').read_bytes()
        ensure(hashlib.sha256(raw).hexdigest()==item['proof'],'source changed')
        lines=[json.loads(l) for l in raw.splitlines()]
        enter=next(p['received'] for t,ev,p in lines if ev=='input' and p['kind']=='commit')
        key=next(p['id'] for t,ev,p in lines if ev=='execute')
        ans=next(p for _,ev,p in lines if ev=='result' and p['id']==key)
        z=measured(ans)
        ensure(z is not None and z['reason']=='stop' and ans['rx']>=enter,'missing first command')
        delta=ans['rx']-enter
        times=[round(z[name]/1e6,6) for name in ('elapsed_us','prefill_us','eval_us')]
        yield dict(**item,route=ans['route'],n=z['eval_count'],wall=delta,full=times[0],
                   pre=times[1],generate=times[2],lead=times[0]-delta)
ks={'EFGH':('EF','HG'),'EF':('EF',),'GH':('HG',)}[sys.argv[2]]
g=[(a,b) for left,right in ks for a,b in zip(firsts(left),firsts(right),strict=True)]
for kind in ('shift','all'):
    sample=[x for x in g if kind=='all' or x[0]['kind']==kind]
    ensure(all(a['goal']==b['goal'] and a['screens']==b['screens'] for a,b in sample),'mismatch')
    print(kind,len(sample),'same first', sum(a['gesture']==b['gesture'] for a,b in sample))
    for seq in zip(*sample):
        print('held',sum(x['route']=='held' for x in seq),
              {key: round(statistics.median(x[key] for x in seq),3)
              for key in ('n','wall','full','pre','generate','lead')},
              'positive',sum(x['lead']>0 for x in seq))
    print('earlier',sum(b['wall']<a['wall'] for a,b in sample))
PY
```
