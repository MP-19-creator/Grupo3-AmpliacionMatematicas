---
deck: GBS en GMAT para una misión a Europa
audience: Tribunal de Ampliación de Matemáticas 1 (Juan Antonio Hernández y al menos otro profesor). Conocen GBS, Richardson y RK embebidos de los milestones; quieren ver que el grupo entiende el método, que lo ha integrado en una herramienta profesional y que mide su coste con honestidad. Después preguntan a cada uno por separado.
register: presented
structure: todo sobre fondo oscuro de la web (tinta #04070F); portada y preguntas con vídeo o captura a sangre; las slides de método con ecuación compuesta sola o con una figura; las de resultados con una figura grande y dos o tres cifras al lado
motif: las capturas y vídeos de la propia web (sonda rosa, Europa azul) y el azul del botón «Ejecutar en GMAT» como único acento
---

## Slide 1
layout: composed
Brief: portada; la escena 3D del tour joviano en bucle a la derecha y el título a la izquierda; la mirada va al vídeo y vuelve al título; referencia: portada de PEI1_Grupo3 (vídeo de la GUI a la derecha, partes numeradas con ponente)
Canvas: ink
Title: GBS en GMAT para una misión a Europa
Visual: video:tour_europa — vídeo de la web, recorrido joviano mayo 2033 a febrero 2034, sonda en rosa y contactos con Europa en azul
Block: freeform
text caption accent at cols 1-6 rows 1-1 | AMPLIACIÓN DE MATEMÁTICAS 1 · PEI 2
text display paper at cols 1-6 rows 2-5 | GBS en GMAT para una misión a Europa
text body muted at cols 1-6 rows 7-7 | 1  Método GBS · Ignacio Pérez González
text body muted at cols 1-6 rows 8-8 | 2  GMAT y C++ · Mario Penin Fernández
text body muted at cols 1-6 rows 9-9 | 3  Misión · Rubén Núñez Cuenca
text body muted at cols 1-6 rows 10-10 | 4  Coste y paralelización · Mario Penin Fernández
text body muted at cols 1-6 rows 11-11 | 5  Arquitectura · Ignacio Pérez González
text caption muted at cols 1-6 rows 12-12 | MUSE · UPM · 2026–2027
Notes:
(Nacho, 0:20) Buenos días. Somos Ignacio, Mario y Rubén. En la PEI 1 construimos nuestro propio motor numérico; en esta hemos llevado un integrador de alto orden, Gragg-Bulirsch-Stoer, desde Python hasta dentro de GMAT, y lo hemos usado para propagar una misión a Europa diseñada en GMAT. Lo que veis a la derecha es nuestra web reproduciendo esa misión con datos de GMAT.

## Slide 2
layout: composed
Brief: el planteamiento entero en una slide; cuatro preguntas paralelas, una por bloque, con el mismo peso; a la izquierda la captura de la transferencia Tierra-Júpiter como ancla visual; la mirada va de la imagen a la lista numerada; referencia: slide 2 de PEI1_Grupo3 (imagen grande a la izquierda y lista a la derecha)
Title: Cinco preguntas guían el trabajo
Visual: img:transferencia_visor — captura de la web, transferencia Tierra-Júpiter 2031-2033 propagada en GMAT
Block: process at cols 7-12
¿Cómo funciona GBS? | Gragg + Richardson
¿Cómo entra en GMAT? | MCP + plugin C++
¿Dónde lo usamos? | misión a Europa
¿Cuánto cuesta? | CPU, GPU y GMAT
¿Cómo se organiza? | arquitectura
Notes:
(Nacho, 0:30) El trabajo responde a cinco preguntas, y la presentación va en ese orden. Primero, cómo funciona numéricamente GBS, que es lo que os voy a contar yo. Después Mario explica cómo lo metemos en GMAT: el servidor MCP para manejar GMAT desde Python y el plugin en C++. Rubén cuenta la misión en la que lo usamos, una transferencia Tierra-Júpiter con una campaña de sobrevuelos de Europa. Mario vuelve para medir cuánto cuesta frente a Runge-Kutta y Dormand-Prince, y qué ganamos paralelizando en CPU y en GPU. Y cierro yo con cómo está organizado el repositorio.

## Slide 3
layout: composed
Brief: una sola ecuación compuesta, el paso de Gragg, con la fila del suavizado y la del desarrollo en h² destacadas por un filete acento; debajo, un esquema mínimo de un paso H partido en 2N subpasos; la mirada va a la línea del desarrollo en potencias pares; referencia: slides de ecuación de PEI1_Grupo3 (ecuación centrada, fila clave en panel de filete acento)
Title: El punto medio de Gragg deja solo errores en potencias pares de h
Visual: eq:gragg — z₁ = z₀ + h f(z₀); z_{i+1} = z_{i−1} + 2h f(z_i), i = 1…M; S = ¼(z_{M−1} + 2z_M + z_{M+1}); S(h) = U(t+H) + c₁h² + c₂h⁴ + …, con h = H/2N
Block: freeform
text caption accent at cols 1-12 rows 10-10 | UN NIVEL · M = 2N SUBPASOS · 2N + 1 EVALUACIONES DE F
Notes:
(Nacho, 1:00) Partimos del módulo Gragg_Burlisch_Stoer.f90 de NumericalHUB, que pasamos a Python. Dentro de un paso grande H hacemos M = 2N subpasos de tamaño h con el punto medio: el primero con Euler y los demás saltando de dos en dos, como un leap-frog. Al final aplicamos el suavizado de Gragg, que promedia los tres últimos valores. Cada nivel cuesta 2N + 1 evaluaciones de F; con seis niveles, 48 por paso.
En la última línea, el error del resultado suavizado solo tiene potencias pares de h: el salto de rana es simétrico y M es par, de modo que los términos impares se cancelan (Gragg, 1965). Eso es lo que hace que la extrapolación de la siguiente slide gane dos órdenes cada vez que añadimos un nivel, en lugar de uno.
En el código está en GBS.py, líneas 18 a 29, y es idéntico en GBS.hpp.

## Slide 4
layout: composed
Brief: la extrapolación como tableau triangular nativo (filas N = 1..4, columnas O(h²) a O(h⁸)) a la izquierda y la fórmula baricéntrica que ejecuta el código a la derecha; la diagonal del tableau en acento porque es lo que se devuelve; referencia: tableau de Neville de NumericalHUB
Title: Extrapolar a h → 0 sube dos órdenes por nivel
Visual: eq:richardson — Ũ = Σⱼ αⱼ Uⱼ / Σⱼ αⱼ, αⱼ = 1 / (xⱼ ∏_{k≠j}(xⱼ − x_k)), xⱼ = 1/(4Nⱼ²)
Block: table at cols 1-6
N | O(h²) | O(h⁴) | O(h⁶) | O(h⁸)
1 | T₁₁ | | |
2 | T₂₁ | T₂₂ | |
3 | T₃₁ | T₃₂ | T₃₃ |
! 4 | T₄₁ | T₄₂ | T₄₃ | T₄₄
Notes:
(Nacho, 0:50) Calculamos el mismo paso H con 2N subpasos, N = 1, 2, 3… Cada resultado es un punto de una función de h², y lo que queremos es su valor en h = 0, donde el error desaparece. Interpolamos un polinomio en h² y lo evaluamos en cero: eso es Richardson.
El tableau de la izquierda es la forma de explicarlo: cada columna elimina un término del error y sube dos órdenes. Con k niveles el método es de orden 2k. El código no construye la tabla: usa la fórmula baricéntrica de la derecha, que da directamente el último elemento de la diagonal. En el plugin llegamos hasta N = 8, es decir, orden 16.

## Slide 5
layout: composed
Brief: la adaptatividad; a la izquierda la figura de error frente a niveles y frente a evaluaciones (GBS contra RK4); a la derecha la ecuación del factor de paso y dos cifras; la mirada va a la pendiente de la curva GBS; referencia: slide 14 de PEI1_Grupo3 (paso adaptativo con captura y la regla al lado)
Title: La diferencia entre dos extrapolaciones sucesivas fija el paso
Visual: img:gbs_niveles — gbs_error_vs_niveles.png, Kepler e = 0,5, un periodo, 40 pasos
Visual: eq:paso — err = ‖U_k − U_{k−1}‖; H_nuevo = H · 0,9 (tol/err)^{1/(2k−1)}, acotado entre 0,1H y 4H
Block: stat-row at cols 8-12
2·10⁻¹⁰ | error con 6 niveles / 1920 evaluaciones
×10 | menos evaluaciones / que RK4 a igual error
Notes:
(Nacho, 0:50) ¿Cómo sabe el método cuántos niveles usar y qué paso dar? Compara las dos últimas extrapolaciones: su diferencia es la estimación del error local. Si está por debajo de la tolerancia, para y acepta el paso; si no, añade otro nivel. En el plugin de GMAT, si ni con ocho niveles converge, rechaza el paso y lo reduce, y el factor de la ecuación ajusta H con el exponente del orden alcanzado. En la versión de Python, el paso lo fija la estabilidad: 0,1 entre el mayor autovalor del jacobiano.
En la figura, el problema de Kepler con excentricidad 0,5 y un periodo: con seis niveles el error de cierre es de 2 por 10 a la menos 10 con 1920 evaluaciones; RK4 necesita unas 20 000 para llegar al mismo error. Por eso lo llevamos a una misión de años.
Este cálculo es nuestro, con el test_gbs.py del repositorio. Mario, ¿cómo lo metemos en GMAT?

## Slide 6
layout: composed
Brief: la cadena de MCP como proceso de cuatro pasos de izquierda a derecha, de la web a GMAT; se dice que el servidor es de terceros; la mirada sigue las flechas; referencia: diagramas de flujo de la memoria de la PEI 1
Title: MCP-GMAT maneja GMAT desde Python, una sesión por proceso
Block: process
web_app.py | prepara el .script en memoria
MCP-GMAT | crea la sesión, valida, ejecuta
worker | subproceso Python con gmatpy
GMAT R2026a | propaga y escribe los reports
Block: freeform
text body muted at cols 1-12 rows 10-11 | Servidor MCP reutilizado sin modificar · 46 herramientas · 4 sesiones en paralelo por defecto
Notes:
(Mario, 1:10) Para manejar GMAT sin abrir su interfaz usamos MCP-GMAT, un servidor MCP que ya existía y que reutilizamos sin modificar. Lo nuestro es el cliente.
El flujo es el de la slide. Nuestra web genera el .script en memoria: cambia el tipo de propagador por el que elige el usuario y redirige los reports a una carpeta temporal, porque GMAT falla con rutas con tildes. El servidor crea una sesión, que es un subproceso de Python con la API de GMAT; le carga el script, lo valida y lo ejecuta. Al terminar leemos los reports.
Como cada sesión es un proceso aislado, podemos lanzar varias a la vez, cuatro por defecto. Lo usaremos más adelante para el porkchop.

## Slide 7
layout: composed
Brief: la traducción de GBS.py a una DLL como cadena de cuatro ficheros, y al lado el fragmento de código que exporta la fábrica a GMAT; el código es la evidencia; referencia: slide 10 de PEI1_Grupo3 (cadena de conceptos con fragmento de código)
Title: GBS entra en GMAT como un plugin en C++
Block: process at cols 1-12 rows 1-4
GBS.py | del Fortran de NumericalHUB
GBS.hpp | mismo núcleo en C++17
GBS_plugin.cpp | clase GBS : Integrator
GBS.dll | plugin de GMAT
Block: freeform at cols 1-12 rows 6-12
panel ink outline muted at cols 1-12 rows 6-12
text caption muted at cols 1-12 rows 6-6 | GBS_plugin.cpp · líneas 263-268
text body paper at cols 1-12 rows 7-12 | extern "C" { GetFactoryCount() → 1 · GetFactoryPointer(0) → new GBSFactory() · SetMessageReceiver(mr) }
Notes:
(Mario, 1:10) Para GMAT el algoritmo tiene que estar en C++. GBS.hpp es el núcleo puro, el mismo punto medio modificado y la misma extrapolación que en Python, sin depender de GMAT. GBS_plugin.cpp es el adaptador que escribimos nosotros: una clase GBS que hereda del Integrator de GMAT y sobrescribe el paso, la estimación de error y la adaptación del paso.
Cada evaluación de F llama al modelo de fuerzas completo de GMAT, y el error lo mide GMAT con su propia norma relativa. Así, la precisión que pide el script significa lo mismo con GBS que con RK89. Otro detalle: no integramos el estado sino su incremento en el paso; si no, el redondeo de posiciones de un millón de kilómetros no deja bajar de la tolerancia.
Abajo veis lo que GMAT busca en cualquier plugin: tres funciones exportadas en C. La importante es GetFactoryPointer, que devuelve la fábrica que sabe crear un propagador llamado GBS.

## Slide 8
layout: composed
Brief: el uso final, a la izquierda la captura de la barra de la web con el selector de propagador y a la derecha los cuatro pasos de compilación; la mirada va del selector al Prop.Type del script; referencia: slide 18 de PEI1_Grupo3 (captura con círculos numerados)
Title: En el script basta con Prop.Type = GBS
Visual: img:barra_superior — captura de la barra superior de la web con el selector «Propagador» y el botón «Ejecutar en GMAT»
Block: process at cols 1-12 rows 6-11
vswhere + MSVC | localiza el compilador
.lib desde DLL | dumpbin → .def → lib
cl /LD /std:c++17 | compila contra GMAT R2026a
startup file | PLUGIN = ../plugins/GBS
Notes:
(Mario, 1:10) Para compilarlo escribimos un script de PowerShell de cuatro pasos. El segundo es el truco: GMAT no distribuye las bibliotecas de enlace, así que las generamos a partir de sus propias DLL exportando los símbolos. Después compilamos contra las cabeceras del código fuente de GMAT R2026a; el último paso, a mano, es registrar el plugin en el fichero de arranque.
Desde ese momento, GBS aparece en GMAT como un propagador más, y en el script basta con Prop.Type = GBS. En nuestra web es una opción del desplegable de arriba: el mismo botón ejecuta la misión con RK89, Dormand-Prince o GBS.
La primera versión del plugin tenía el paso fijo y siempre agotaba los ocho niveles; la misión de años no terminaba. El control de paso que ha contado Nacho es lo que lo arregló. Rubén, la misión.

## Slide 9
layout: composed
Brief: la misión entera; vídeo de la transferencia a la izquierda y una línea temporal con cinco hitos a la derecha, el sobrevuelo real de Europa como hito de giro; referencia: slide 2 de PEI1_Grupo3 (imagen grande con la historia al lado)
Title: 1089 días: de la Tierra a diez encuentros con Europa
Visual: video:transferencia — vídeo de la web, transferencia Tierra-Júpiter del 27 feb 2031 al 7 may 2033
Block: timeline at cols 7-12
27 feb 2031 | salida, v∞ = 9,0 km/s
! 7 may 2033 | sobrevuelo de Europa a 100 km
mayo 2033 | JOI, 1,17 km/s
2033–2034 | 9 contactos simulados
19 feb 2034 | fin, periodo de 14,2 d
Notes:
(Rubén, 1:00) La misión sale de la Tierra el 27 de febrero de 2031 con una velocidad de exceso hiperbólico de 9 kilómetros por segundo. Tras 801 días de crucero llega a Júpiter, y el 7 de mayo de 2033 sobrevuela Europa a 100 kilómetros. Después hace la inserción en órbita joviana, de 1,17 km/s, y una campaña de nueve contactos más con Europa que va cerrando la órbita: el periodo baja de 85 días a 14. En total son 1089 días y 1,35 km/s de Δv propulsivo en Júpiter.
El vídeo es nuestra web reproduciendo la salida de GMAT.

## Slide 10
layout: composed
Brief: los dos scripts de GMAT que hacen el trabajo, como dos tarjetas iguales; al lado la captura del porkchop que sale del primero; referencia: slide 17 de PEI1_Grupo3 (tarjetas de cristal con filete)
Title: Dos scripts de GMAT cubren la misión
Visual: img:porkchop — captura del panel porkchop de la web (Δv de salida + JOI), mínimo 10,513 km/s
Block: card-grid at cols 1-7
Europa_Porkchop.script | busca la ventana de lanzamiento / 31 × 74 = 2294 celdas de Lambert
Mision_Europa_congelada.script | propaga la misión elegida / 3 propagadores, 21 tramos Propagate
Notes:
(Rubén, 1:00) Trabajamos con dos scripts de GMAT. El primero barre las fechas de salida y de llegada: 31 fechas de salida por 74 de llegada, 2294 combinaciones, cada una resuelta con Lambert y propagada. De ahí sale el porkchop de la derecha, cuyo mínimo es de 10,5 km/s con salida a finales de febrero de 2031.
El segundo propaga la misión ya elegida, con los Δv congelados. Tiene tres propagadores: el del crucero, con Sol y Júpiter como masas puntuales; el de la llegada, que añade Europa; y el de la campaña joviana, con Júpiter y el Sol. Los nueve contactos siguientes no se propagan con la gravedad de Europa: cada asistencia se aplica como un cambio de velocidad instantáneo, como en cónicas empalmadas. Para comparar integradores solo cambiamos el tipo de esos tres propagadores; nada más del script se toca.

## Slide 11
layout: composed
Brief: contraste entre los dos regímenes dinámicos; dos capturas en planta, una por fase, con dos o tres cifras debajo de cada una; la fase joviana se gana el acento porque es donde el paso varía y GBS aporta precisión, y la línea de cierre lo dice; referencia: comparaciones lado a lado de UPMSat-4 (heredado frente a diseñado)
Title: Crucero y fase joviana son dos problemas numéricos distintos
Visual: img:crucero_planta — captura en planta de la transferencia heliocéntrica
Visual: img:joviana_planta — captura en planta de la campaña joviana
Block: comparison
Crucero heliocéntrico | Sol + Júpiter / elipse suave, 801 días / el paso apenas cambia
! Fase joviana | Júpiter + Sol (Europa en la llegada) / e de 0,91 a 0,70, perijove ≈ 7 RJ / el paso cambia en dos órdenes
Block: freeform
text body paper at cols 1-12 rows 12-12 | Análisis: RK89 basta en el crucero; GBS aporta precisión en la fase joviana
Notes:
(Rubén, 1:00) La misión mezcla dos problemas numéricos. En el crucero la órbita es una elipse heliocéntrica suave: la curvatura cambia poco y un Runge-Kutta de orden alto da pasos largos sin problema. En la fase joviana la órbita es excéntrica, con e entre 0,91 y 0,70: el perijove está a unos 7 radios de Júpiter y el apojove baja de 149 a 40. Con ese contraste el paso adecuado cambia en dos órdenes de magnitud, y en la llegada se pasa a 100 km de Europa.
Ahí es donde un método de orden variable como GBS tiene sentido: sube de nivel cerca del perijove y da pasos largos lejos. Este reparto es un análisis nuestro: en GMAT hemos ejecutado la misión entera con un solo integrador cada vez, no uno por fase. En el problema de Kepler con e = 0,86, GBS llega a 4 por 10 a la menos 11 con unas 2900 evaluaciones, donde Dormand-Prince de orden 8 se queda en torno a 10 a la menos 6; está en la reserva.

## Slide 12
layout: composed
Brief: la validación cruzada; las dos capturas de Europa, RK89 y GBS, lado a lado con el mismo encuadre, y debajo una tabla de cuatro filas; la conclusión es que coinciden, no que uno gane; referencia: tablas de resultados de la memoria de la PEI 1
Title: GBS reproduce la misión de RK89 en GMAT
Visual: img:europa_rk89 — captura del visor 3D, observación de Europa con RungeKutta89
Visual: img:europa_gbs — captura del visor 3D, observación de Europa con GBS (plugin DLL)
Block: table at cols 1-12 rows 7-12
 | RungeKutta89 | GBS (plugin)
Pasos | 8075 | 7876
Diferencia final con la v23 | 55,4 km | 51,7 km
Periodo final | 14,1946 d | 14,1945 d
Tiempo de GMAT | 2,4 s | 5,1 s
Notes:
(Rubén, 1:00) Con el mismo script ejecutamos la misión con RK89, el integrador por defecto de GMAT, y con nuestro GBS. Las dos trayectorias son indistinguibles en la escena. Los Δv están fijados en el script, así que comparamos lo que sale de la propagación: los radios de perijove y apojove tras cada contacto coinciden en una parte en cien mil y el periodo final difiere en 8 segundos. Las dos acaban a unos 50 km de la v23, que es otra ejecución de RK89 y no la solución exacta, y a 107 km entre sí tras 288 días de órbita excéntrica. GBS da 200 pasos menos.
Esto valida el plugin dentro de GMAT. En coste pierde: tarda el doble. Mario, ¿cuánto cuesta cada uno?

## Slide 13
layout: composed
Brief: la comparativa real en GMAT sobre la órbita LEO de referencia, con la captura de la pestaña «Esfuerzo computacional» de la web (tiempo y pasos de cinco propagadores, GBS en rosa); al lado, dos cifras; la mirada va a la barra rosa más baja; referencia: slide 19 de PEI1_Grupo3 (captura de la GUI con la medida al lado)
Title: En una órbita LEO, GBS es el propagador más rápido de GMAT
Visual: img:leo_gmat — captura de la pestaña Esfuerzo computacional, órbita LEO de 12 000 s: tiempo de GMAT y número de pasos de GBS, RK68, RK89, PD78 y PD45
Block: stat-row at cols 10-12
83 | pasos de GBS / frente a 123 de RK89
0,121 s | GBS / 0,136 s RK89 · 0,182 s PD78
Notes:
(Mario, 1:00) Primero, lo que medimos dentro de GMAT. En la pestaña de esfuerzo computacional de la web lanzamos la misma órbita LEO, de 12 000 segundos, con cinco propagadores: nuestro GBS, los dos Runge-Kutta y los dos Prince-Dormand de GMAT.
GBS es el que menos pasos da, 83, frente a 123 de RK89 y 898 de Prince-Dormand 4(5), y el más rápido: 0,121 segundos frente a 0,136 de RK89 y 0,18 de los Prince-Dormand. Los cinco llegan a la misma deriva del semieje, 0,283 km, así que la precisión es la misma.
En la misión a Europa, que ha contado Rubén, pasa lo contrario: GBS tarda el doble que RK89. Para entender por qué hay que mirar el coste por evaluación.

## Slide 14
layout: composed
Brief: el diagrama trabajo-precisión de los cuatro métodos en Python ocupa la slide; al lado, dos cifras que dicen dónde gana cada uno; la mirada va a la curva rosa que baja más que ninguna; referencia: work-precision diagrams de Hairer y Wanner
Title: Hasta 10⁻¹¹ DOP853 gasta menos; por debajo, solo llega GBS
Visual: img:trabajo_evals — trabajo_precision_evals.png, error de cierre frente a evaluaciones de f, Kepler e = 0,5, un periodo
Block: stat-row at cols 9-12
806 | evaluaciones DOP853 / error 10⁻¹⁰
5·10⁻¹⁴ | GBS adaptativo / 4059 evaluaciones
Notes:
(Mario, 1:00) Para ver el coste real usamos el diagrama trabajo-precisión: en horizontal, cuántas veces evaluamos el campo de fuerzas; en vertical, el error al cerrar una órbita de Kepler, que conocemos exactamente. Cuanto más abajo y a la izquierda, mejor.
RK4 de paso fijo es el más caro: 25 600 evaluaciones para un error de 10 a la menos 10. Dormand-Prince de orden 8 lo consigue con 806, treinta veces menos. GBS cuesta más que DOP853 hasta 10 a la menos 11, pero es el único que baja hasta 5 por 10 a la menos 14.
Ojo con comparar umbrales: aquí el error es absoluto, de cierre en Kepler; la Accuracy de GMAT es una tolerancia relativa por paso. Nuestra explicación de las dos medidas de GMAT, que no hemos aislado con un experimento: en la LEO, suave, GBS da pasos largos y gana; en la misión a Europa cada maniobra corta la propagación y GBS tiene que volver a arrancar con pasos pequeños, de modo que paga su coste por paso sin aprovechar el orden alto. Datos del GBS de Python y de scipy, en presentacion/figuras/benchmarks.

## Slide 15
layout: composed
Brief: el porkchop entero en los cuatro backends como barras horizontales de la web, de 33 minutos a 0,19 s; tres cifras de la aceleración encima; la mirada recorre las barras de arriba abajo; referencia: la pestaña Paralelización de la propia web
Title: El porkchop baja de 33 minutos en GMAT a 0,19 s en GPU
Visual: img:par_porkchop — captura de la pestaña Paralelización: 2294 celdas en GMAT 1 núcleo, GMAT 4 núcleos, CPU NumPy y GPU CUDA
Block: stat-row at rows 1-3
33,2 min | GMAT, 1 núcleo
14,0 min | GMAT, 4 sesiones MCP
0,19 s | GPU, kernel CUDA
Notes:
(Mario, 1:00) La misión es una sola trayectoria encadenada y no se puede repartir. El porkchop sí: 2294 celdas independientes, cada una una semilla de Lambert y una propagación.
En GMAT, con una sola sesión, las 2294 celdas tardan 33 minutos. Con cuatro sesiones MCP a la vez bajan a 14, un 2,4. Si sacamos la física de GMAT y la escribimos nosotros, NumPy en un núcleo lo hace en menos de un segundo, y la GPU, con un kernel CUDA propio que asigna una trayectoria a cada hilo y ejecuta el mismo GBS, en 0,19 segundos. GPU y CPU dan el mismo resultado con un error relativo de 10 a la menos 8.
La comparación con GMAT no es justa del todo: GMAT usa un modelo de fuerzas completo y arranca una sesión por lote. Lo que mide es cuánto se gana con un modelo más sencillo y en paralelo.

## Slide 16
layout: composed
Brief: el escalado en CPU con la captura de la web (tiempo con 1, 2 y 4 sesiones y speedup frente al ideal); la mirada va a la distancia entre la curva real y la ideal; una línea de cierre; referencia: speedup charts de los informes de HPC
Title: Cuatro sesiones de GMAT aceleran 1,6 veces, lejos del ideal de 4
Visual: img:par_cpu — captura de la pestaña Paralelización: 48 celdas en 1, 2 y 4 sesiones GMAT, tiempo total y speedup frente al ideal
Block: freeform
text body paper at cols 9-12 rows 5-8 | Arrancar GMAT y cargar las efemérides pesa como 12 celdas; con 2294 el speedup sube a 2,4
Notes:
(Mario, 1:00) Con 48 celdas medimos el escalado en CPU. Una sesión tarda 41,6 segundos; dos, 38,9; cuatro, 26,1. Un 1,6 con cuatro núcleos, cuando lo ideal sería 4: la eficiencia se queda en el 40 %.
La razón es el coste fijo de cada sesión de GMAT: arrancar el proceso, cargar el script y las efemérides pesa tanto como propagar 12 celdas. Con el porkchop entero, 2294 celdas, ese coste se reparte mejor y el speedup sube a 2,4.

## Slide 17
layout: composed
Brief: el escalado en GPU con la gráfica log-log de la web (Lambert y GBS en CPU, GPU vectorizada y kernel CUDA); la mirada va a la línea rosa del kernel, siempre la más baja; una línea de cierre; referencia: la figura de escalado de la propia web
Title: El kernel CUDA es 312 veces más rápido que NumPy con 1,8·10⁵ trayectorias
Visual: img:par_gpu — captura de la pestaña Paralelización: tiempo frente a N de 2294 a 703 961 trayectorias, en escala log-log
Block: freeform
text body paper at cols 1-12 rows 12-12 | Con CuPy la GPU pierde hasta 10⁴ trayectorias: lanza unos 15 kernels por paso
Notes:
(Mario, 1:00) En la GPU probamos dos versiones. La vectorizada con CuPy es el mismo código que NumPy, pero lanza unos quince kernels por paso, y con pocas trayectorias pierde contra la CPU: 1,5 segundos frente a 0,92 con 2294. El kernel propio integra cada trayectoria entera en un único lanzamiento y gana desde el principio: 0,022 segundos con 2294 y 0,6 con 177 000, 312 veces menos que NumPy. Con 700 000 trayectorias tarda 2,4 segundos.
La referencia de un núcleo es NumPy en Python, no C; contra un código compilado la ganancia sería menor. Nacho, la arquitectura.
## Slide 18
layout: composed
Brief: la arquitectura en tres capas con la figura del repositorio rehecha en la paleta oscura; la mirada recorre de izquierda a derecha las tres tarjetas; referencia: slide 17 de PEI1_Grupo3 (tres capas desacopladas)
Title: El repositorio mantiene las tres capas de la PEI 1 alrededor de GMAT
Visual: img:arquitectura — arquitectura_pei2_es.png rehecha en oscuro (space_physics, numerical_engine, gui_orchestrator y NASA GMAT)
Block: freeform
text caption muted at cols 1-12 rows 12-12 | Pendiente: el cliente de GMAT comparte fichero con el servidor de la web
Notes:
(Nacho, 1:20) El repositorio mantiene las tres capas de la PEI 1. space_physics es el problema: los dos scripts de GMAT que ha contado Rubén y kepler.py, que usamos para los tests y en la GPU. numerical_engine son las matemáticas: GBS.py y su versión en C++ compilada a DLL. gui_orchestrator es la conexión y el resultado: web_app.py, que es a la vez el servidor de la web y el cliente de GMAT, y la página, index.html y app.js.
La regla es la misma que en la PEI 1: la física no sabe nada del integrador, el motor no sabe nada de la interfaz, y la web solo recibe datos ya calculados. Por eso pudimos cambiar el integrador dentro de GMAT sin tocar ni los scripts ni la web.
Alrededor de las tres capas están los estudios, que reutilizan sus funciones: propagacion_gpu.py importa richardson_extrapolation de GBS.py y F_kepler de kepler.py; la paralelización en CPU y comparativa.py llaman al cliente de GMAT de web_app.py. Esa es la dependencia que queda por limpiar: el cliente de GMAT vive en el mismo fichero que el servidor de la web.

## Slide 19
layout: composed
Brief: una evaluación de principio a fin como proceso de cinco pasos numerados, los mismos números que la figura de la slide anterior; la mirada sigue la numeración; referencia: slide 18 de PEI1_Grupo3 (círculos numerados)
Title: Una evaluación recorre cinco funciones, del .script a la web
Block: process
simular_mision_europa | lee el .script
preparar_script | Prop.Type y rutas
ejecutar_script_gmat | sesión MCP con GBS.dll
procesar_mision_europa | contactos, Δv, error
guardar_cache | JSON que dibuja app.js
Notes:
(Nacho, 1:40) Seguimos una evaluación, función a función. Al pulsar «Ejecutar en GMAT», app.js llama al servidor, y simular_mision_europa lee el .script de space_physics. preparar_script cambia sobre una copia en memoria el tipo de los tres propagadores, lleva los reports a una carpeta temporal sin tildes y añade un report para la escena 3D. ejecutar_script_gmat abre una sesión MCP, carga el script, lo valida y lo ejecuta; GMAT ha cargado GBS.dll al arrancar y propaga cada tramo con él. procesar_mision_europa lee los reports y calcula los contactos con Europa, los Δv y la diferencia con la versión de referencia. guardar_cache lo escribe en JSON y app.js lo dibuja.
La segunda vez que pedís la misma misión con el mismo integrador, la web la muestra al instante desde ese JSON, sin volver a llamar a GMAT.

## Slide 20
layout: section
Brief: cierre con la herramienta entera; captura a casi pantalla completa de la observación de Europa, con el panel de indicadores; sin texto añadido salvo el título; referencia: slide 22 de PEI1_Grupo3 (demo en vivo)
Title: La web reúne GMAT, GBS y los resultados en una pantalla
Visual: img:europa_pantalla — 03_noche_europa_RK89_pantalla.png, observación de Europa con contactos, indicadores de la campaña y distancia a Júpiter
Notes:
(Nacho, 1:20) Esta es la herramienta completa. Arriba se elige el propagador y se ejecuta en GMAT; en el centro, la escena 3D con la sonda y Europa; a la derecha, los contactos, los indicadores de la campaña y la distancia a Júpiter frente al tiempo.
Hemos programado GBS, lo hemos llevado a C++ dentro de GMAT, hemos comprobado que reproduce la misión de RK89 y hemos medido cuándo compensa y cuánto se gana paralelizando. Los siguientes pasos son ejecutar en GMAT cada fase con su integrador y separar el cliente de GMAT de la web. Gracias; si queréis, os la enseñamos en directo.

## Slide 21
layout: section
Brief: preguntas; el menú de la web a sangre, con «Preguntas» encima; referencia: slide 23 de PEI1_Grupo3
Canvas: ink
Title: Preguntas
Visual: img:menu — 01_menu_noche.png, menú principal de la web con las tarjetas Júpiter y Customize
Notes:
Preguntas probables y quién responde. Por qué potencias pares (Nacho); por qué GBS tarda más en GMAT si da menos pasos (Mario: más evaluaciones de F por paso); por qué no hay un integrador por fase (Rubén: análisis, ver R3); por qué la GPU gana tanto (Mario: base NumPy y modelo de Kepler, ver R2); por qué GBS gana en LEO y pierde en Europa (Mario: maniobras y tramos que reinician el paso).

## Slide 22
layout: composed
Brief: reserva; la derivación de Richardson baricéntrica completa como ecuación compuesta; referencia: slide 25 de PEI1_Grupo3
Title: Richardson en forma baricéntrica
Visual: eq:richardson_completa — P(x) = Σⱼ Lⱼ(x) Uⱼ con x = h²; P(0) = Σⱼ αⱼ Uⱼ / Σⱼ αⱼ; αⱼ = 1/(xⱼ ∏_{k≠j}(xⱼ − x_k)); equivalente al elemento T_kk del tableau de Aitken-Neville
Block: freeform
text caption accent at cols 1-12 rows 1-1 | R · RESERVA
Notes:
Reserva. La forma baricéntrica evalúa en x = 0 el polinomio interpolador de Lagrange de los resultados Uⱼ frente a xⱼ = hⱼ². Da lo mismo que la diagonal del tableau de Neville, sin guardar la tabla. En el código, xⱼ = (hⱼ/H)² = 1/(4Nⱼ²); escalar las x no cambia los pesos normalizados. GBS.py líneas 32-48; GBS.hpp líneas 37-60.

## Slide 23
layout: composed
Brief: reserva; las advertencias de las medidas de coste, como lista corta; referencia: anexos de la memoria de la PEI 1
Title: Lo que limitan las medidas de coste
Block: card-grid
GMAT ≠ NumPy | GMAT con modelo de fuerzas completo / NumPy y GPU con Kepler
Un núcleo = NumPy | contra C la GPU ganaría menos
Kepler ≠ misión | umbral absoluto en Python / Accuracy relativa en GMAT
GBS fijo, 40 pasos | curva conservadora / sin optimizar
Block: freeform
text caption accent at cols 1-12 rows 1-1 | R · RESERVA
Notes:
Reserva. Fuentes: esfuerzo_computacional/resultados/bench_leo.json, tests/resultados/benchmark_gmat.csv y benchmark_gpu.csv, y presentacion/figuras/benchmarks/benchmark_precision.csv. Hardware: Intel i7-11390H (4 núcleos, 8 hilos) y RTX 3050 Laptop 4 GB en float64.

## Slide 24
layout: composed
Brief: reserva; el argumento de la slide 11 con números, Kepler con e = 0,86; referencia: la figura de la slide 13
Title: Con e = 0,86, GBS baja a 4·10⁻¹¹ donde DOP853 se queda en 10⁻⁶
Visual: img:kepler_e086 — kepler_error_vs_coste.png, GBS frente a RK45 y DOP853 en Kepler con e = 0,0245 y e = 0,86
Block: freeform
text caption accent at cols 1-12 rows 1-1 | R · RESERVA
Notes:
Reserva. Con tolerancia 10⁻⁹ y e = 0,86, GBS da un error de cierre de 3,8·10⁻¹¹ con 2928 evaluaciones de F (sin contar las del jacobiano); DOP853 se queda en torno a 10⁻⁶ con un número parecido. La tolerancia no significa lo mismo en GBS.py y en scipy. Experimento en Python, no en GMAT.
