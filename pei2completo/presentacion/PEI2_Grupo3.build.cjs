/*
 * PEI2_Grupo3.build.cjs - deck de la PEI 2 (Ampliación de Matemáticas 1), look «identidad del proyecto»
 * sacado de la web (active/gui_orchestrator/style.css, tema noche).
 *
 *   python .slides/gen_content.py PEI2_Grupo3.deck.md PEI2_Grupo3.build.cjs   (rellena C)
 *   python <skill>/scripts/inject_assets.py PEI2_Grupo3.build.cjs --assets .slides/assets assets --eq assets/eq/eq.json
 *   node --permission ... PEI2_Grupo3.build.cjs --tokens .slides/tokens.cjs --out PEI2_Grupo3.pptx
 */
const argv = process.argv.slice(2);
function arg(name) { const i = argv.indexOf(name); return i >= 0 && i + 1 < argv.length ? argv[i + 1] : null; }
const tokensPath = arg("--tokens"), outPath = arg("--out");
if (!tokensPath || !outPath) { console.error("usage: node PEI2_Grupo3.build.cjs --tokens <tokens.cjs> --out <deck.pptx>"); process.exit(2); }
const T = require(require("path").resolve(tokensPath));
const pptxgen = T.loadPptxgen();
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";

const C = JSON.parse("{\"s1\": {\"title\": \"GBS en GMAT para una misión a Europa\", \"notes\": \"(Nacho, 0:20) Buenos días. Somos Ignacio, Mario y Rubén. En la PEI 1 construimos nuestro propio motor numérico; en esta hemos llevado un integrador de alto orden, Gragg-Bulirsch-Stoer, desde Python hasta dentro de GMAT, y lo hemos usado para propagar una misión a Europa diseñada en GMAT. Lo que veis a la derecha es nuestra web reproduciendo esa misión con datos de GMAT.\", \"visuals\": [\"tour_europa\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption accent at cols 1-6 rows 1-1\", \"AMPLIACIÓN DE MATEMÁTICAS 1 · PEI 2\"], [\"text display paper at cols 1-6 rows 2-5\", \"GBS en GMAT para una misión a Europa\"], [\"text body muted at cols 1-6 rows 7-7\", \"1  Método GBS · Ignacio Pérez González\"], [\"text body muted at cols 1-6 rows 8-8\", \"2  GMAT y C++ · Mario Penin Fernández\"], [\"text body muted at cols 1-6 rows 9-9\", \"3  Misión · Rubén Núñez Cuenca\"], [\"text body muted at cols 1-6 rows 10-10\", \"4  Coste y paralelización · Mario Penin Fernández\"], [\"text body muted at cols 1-6 rows 11-11\", \"5  Arquitectura · Ignacio Pérez González\"], [\"text caption muted at cols 1-6 rows 12-12\", \"MUSE · UPM · 2026–2027\"]]}]}, \"s2\": {\"title\": \"Cinco preguntas guían el trabajo\", \"notes\": \"(Nacho, 0:30) El trabajo responde a cinco preguntas, y la presentación va en ese orden. Primero, cómo funciona numéricamente GBS, que es lo que os voy a contar yo. Después Mario explica cómo lo metemos en GMAT: el servidor MCP para manejar GMAT desde Python y el plugin en C++. Rubén cuenta la misión en la que lo usamos, una transferencia Tierra-Júpiter con una campaña de sobrevuelos de Europa. Mario vuelve para medir cuánto cuesta frente a Runge-Kutta y Dormand-Prince, y qué ganamos paralelizando en CPU y en GPU. Y cierro yo con cómo está organizado el repositorio.\", \"visuals\": [\"transferencia_visor\"], \"blocks\": [{\"type\": \"process\", \"at\": \"cols 7-12\", \"items\": [[\"¿Cómo funciona GBS?\", \"Gragg + Richardson\"], [\"¿Cómo entra en GMAT?\", \"MCP + plugin C++\"], [\"¿Dónde lo usamos?\", \"misión a Europa\"], [\"¿Cuánto cuesta?\", \"CPU, GPU y GMAT\"], [\"¿Cómo se organiza?\", \"arquitectura\"]]}]}, \"s3\": {\"title\": \"El punto medio de Gragg deja solo errores en potencias pares de h\", \"notes\": \"(Nacho, 1:00) Partimos del módulo Gragg_Burlisch_Stoer.f90 de NumericalHUB, que pasamos a Python. Dentro de un paso grande H hacemos M = 2N subpasos de tamaño h con el punto medio: el primero con Euler y los demás saltando de dos en dos, como un leap-frog. Al final aplicamos el suavizado de Gragg, que promedia los tres últimos valores. Cada nivel cuesta 2N + 1 evaluaciones de F; con seis niveles, 48 por paso.\\nEn la última línea, el error del resultado suavizado solo tiene potencias pares de h: el salto de rana es simétrico y M es par, de modo que los términos impares se cancelan (Gragg, 1965). Eso es lo que hace que la extrapolación de la siguiente slide gane dos órdenes cada vez que añadimos un nivel, en lugar de uno.\\nEn el código está en GBS.py, líneas 18 a 29, y es idéntico en GBS.hpp.\", \"visuals\": [\"gragg\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption accent at cols 1-12 rows 10-10\", \"UN NIVEL · M = 2N SUBPASOS · 2N + 1 EVALUACIONES DE F\"]]}]}, \"s4\": {\"title\": \"Extrapolar a h → 0 sube dos órdenes por nivel\", \"notes\": \"(Nacho, 0:50) Calculamos el mismo paso H con 2N subpasos, N = 1, 2, 3… Cada resultado es un punto de una función de h², y lo que queremos es su valor en h = 0, donde el error desaparece. Interpolamos un polinomio en h² y lo evaluamos en cero: eso es Richardson.\\nEl tableau de la izquierda es la forma de explicarlo: cada columna elimina un término del error y sube dos órdenes. Con k niveles el método es de orden 2k. El código no construye la tabla: usa la fórmula baricéntrica de la derecha, que da directamente el último elemento de la diagonal. En el plugin llegamos hasta N = 8, es decir, orden 16.\", \"visuals\": [\"richardson\"], \"blocks\": [{\"type\": \"table\", \"at\": \"cols 1-6\", \"items\": [[\"N\", \"O(h²)\", \"O(h⁴)\", \"O(h⁶)\", \"O(h⁸)\"], [\"1\", \"T₁₁\", \"| |\"], [\"2\", \"T₂₁\", \"T₂₂\", \"|\"], [\"3\", \"T₃₁\", \"T₃₂\", \"T₃₃ |\"], [\"! 4\", \"T₄₁\", \"T₄₂\", \"T₄₃\", \"T₄₄\"]]}]}, \"s5\": {\"title\": \"La diferencia entre dos extrapolaciones sucesivas fija el paso\", \"notes\": \"(Nacho, 0:50) ¿Cómo sabe el método cuántos niveles usar y qué paso dar? Compara las dos últimas extrapolaciones: su diferencia es la estimación del error local. Si está por debajo de la tolerancia, para y acepta el paso; si no, añade otro nivel. En el plugin de GMAT, si ni con ocho niveles converge, rechaza el paso y lo reduce, y el factor de la ecuación ajusta H con el exponente del orden alcanzado. En la versión de Python, el paso lo fija la estabilidad: 0,1 entre el mayor autovalor del jacobiano.\\nEn la figura, el problema de Kepler con excentricidad 0,5 y un periodo: con seis niveles el error de cierre es de 2 por 10 a la menos 10 con 1920 evaluaciones; RK4 necesita unas 20 000 para llegar al mismo error. Por eso lo llevamos a una misión de años.\\nEste cálculo es nuestro, con el test_gbs.py del repositorio. Mario, ¿cómo lo metemos en GMAT?\", \"visuals\": [\"gbs_niveles\", \"paso\"], \"blocks\": [{\"type\": \"stat-row\", \"at\": \"cols 8-12\", \"items\": [[\"2·10⁻¹⁰\", \"error con 6 niveles / 1920 evaluaciones\"], [\"×10\", \"menos evaluaciones / que RK4 a igual error\"]]}]}, \"s6\": {\"title\": \"MCP-GMAT maneja GMAT desde Python, una sesión por proceso\", \"notes\": \"(Mario, 1:10) Para manejar GMAT sin abrir su interfaz usamos MCP-GMAT, un servidor MCP que ya existía y que reutilizamos sin modificar. Lo nuestro es el cliente.\\nEl flujo es el de la slide. Nuestra web genera el .script en memoria: cambia el tipo de propagador por el que elige el usuario y redirige los reports a una carpeta temporal, porque GMAT falla con rutas con tildes. El servidor crea una sesión, que es un subproceso de Python con la API de GMAT; le carga el script, lo valida y lo ejecuta. Al terminar leemos los reports.\\nComo cada sesión es un proceso aislado, podemos lanzar varias a la vez, cuatro por defecto. Lo usaremos más adelante para el porkchop.\", \"visuals\": [], \"blocks\": [{\"type\": \"process\", \"at\": \"\", \"items\": [[\"web_app.py\", \"prepara el .script en memoria\"], [\"MCP-GMAT\", \"crea la sesión, valida, ejecuta\"], [\"worker\", \"subproceso Python con gmatpy\"], [\"GMAT R2026a\", \"propaga y escribe los reports\"]]}, {\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text body muted at cols 1-12 rows 10-11\", \"Servidor MCP reutilizado sin modificar · 46 herramientas · 4 sesiones en paralelo por defecto\"]]}]}, \"s7\": {\"title\": \"GBS entra en GMAT como un plugin en C++\", \"notes\": \"(Mario, 1:10) Para GMAT el algoritmo tiene que estar en C++. GBS.hpp es el núcleo puro, el mismo punto medio modificado y la misma extrapolación que en Python, sin depender de GMAT. GBS_plugin.cpp es el adaptador que escribimos nosotros: una clase GBS que hereda del Integrator de GMAT y sobrescribe el paso, la estimación de error y la adaptación del paso.\\nCada evaluación de F llama al modelo de fuerzas completo de GMAT, y el error lo mide GMAT con su propia norma relativa. Así, la precisión que pide el script significa lo mismo con GBS que con RK89. Otro detalle: no integramos el estado sino su incremento en el paso; si no, el redondeo de posiciones de un millón de kilómetros no deja bajar de la tolerancia.\\nAbajo veis lo que GMAT busca en cualquier plugin: tres funciones exportadas en C. La importante es GetFactoryPointer, que devuelve la fábrica que sabe crear un propagador llamado GBS.\", \"visuals\": [], \"blocks\": [{\"type\": \"process\", \"at\": \"cols 1-12 rows 1-4\", \"items\": [[\"GBS.py\", \"del Fortran de NumericalHUB\"], [\"GBS.hpp\", \"mismo núcleo en C++17\"], [\"GBS_plugin.cpp\", \"clase GBS : Integrator\"], [\"GBS.dll\", \"plugin de GMAT\"]]}, {\"type\": \"freeform\", \"at\": \"cols 1-12 rows 6-12\", \"items\": [[\"panel ink outline muted at cols 1-12 rows 6-12\"], [\"text caption muted at cols 1-12 rows 6-6\", \"GBS_plugin.cpp · líneas 263-268\"], [\"text body paper at cols 1-12 rows 7-12\", \"extern \\\"C\\\" { GetFactoryCount() → 1 · GetFactoryPointer(0) → new GBSFactory() · SetMessageReceiver(mr) }\"]]}]}, \"s8\": {\"title\": \"En el script basta con Prop.Type = GBS\", \"notes\": \"(Mario, 1:10) Para compilarlo escribimos un script de PowerShell de cuatro pasos. El segundo es el truco: GMAT no distribuye las bibliotecas de enlace, así que las generamos a partir de sus propias DLL exportando los símbolos. Después compilamos contra las cabeceras del código fuente de GMAT R2026a; el último paso, a mano, es registrar el plugin en el fichero de arranque.\\nDesde ese momento, GBS aparece en GMAT como un propagador más, y en el script basta con Prop.Type = GBS. En nuestra web es una opción del desplegable de arriba: el mismo botón ejecuta la misión con RK89, Dormand-Prince o GBS.\\nLa primera versión del plugin tenía el paso fijo y siempre agotaba los ocho niveles; la misión de años no terminaba. El control de paso que ha contado Nacho es lo que lo arregló. Rubén, la misión.\", \"visuals\": [\"barra_superior\"], \"blocks\": [{\"type\": \"process\", \"at\": \"cols 1-12 rows 6-11\", \"items\": [[\"vswhere + MSVC\", \"localiza el compilador\"], [\".lib desde DLL\", \"dumpbin → .def → lib\"], [\"cl /LD /std:c++17\", \"compila contra GMAT R2026a\"], [\"startup file\", \"PLUGIN = ../plugins/GBS\"]]}]}, \"s9\": {\"title\": \"1089 días: de la Tierra a diez encuentros con Europa\", \"notes\": \"(Rubén, 1:00) La misión sale de la Tierra el 27 de febrero de 2031 con una velocidad de exceso hiperbólico de 9 kilómetros por segundo. Tras 801 días de crucero llega a Júpiter, y el 7 de mayo de 2033 sobrevuela Europa a 100 kilómetros. Después hace la inserción en órbita joviana, de 1,17 km/s, y una campaña de nueve contactos más con Europa que va cerrando la órbita: el periodo baja de 85 días a 14. En total son 1089 días y 1,35 km/s de Δv propulsivo en Júpiter.\\nEl vídeo es nuestra web reproduciendo la salida de GMAT.\", \"visuals\": [\"transferencia\"], \"blocks\": [{\"type\": \"timeline\", \"at\": \"cols 7-12\", \"items\": [[\"27 feb 2031\", \"salida, v∞ = 9,0 km/s\"], [\"! 7 may 2033\", \"sobrevuelo de Europa a 100 km\"], [\"mayo 2033\", \"JOI, 1,17 km/s\"], [\"2033–2034\", \"9 contactos simulados\"], [\"19 feb 2034\", \"fin, periodo de 14,2 d\"]]}]}, \"s10\": {\"title\": \"Dos scripts de GMAT cubren la misión\", \"notes\": \"(Rubén, 1:00) Trabajamos con dos scripts de GMAT. El primero barre las fechas de salida y de llegada: 31 fechas de salida por 74 de llegada, 2294 combinaciones, cada una resuelta con Lambert y propagada. De ahí sale el porkchop de la derecha, cuyo mínimo es de 10,5 km/s con salida a finales de febrero de 2031.\\nEl segundo propaga la misión ya elegida, con los Δv congelados. Tiene tres propagadores: el del crucero, con Sol y Júpiter como masas puntuales; el de la llegada, que añade Europa; y el de la campaña joviana, con Júpiter y el Sol. Los nueve contactos siguientes no se propagan con la gravedad de Europa: cada asistencia se aplica como un cambio de velocidad instantáneo, como en cónicas empalmadas. Para comparar integradores solo cambiamos el tipo de esos tres propagadores; nada más del script se toca.\", \"visuals\": [\"porkchop\"], \"blocks\": [{\"type\": \"card-grid\", \"at\": \"cols 1-7\", \"items\": [[\"Europa_Porkchop.script\", \"busca la ventana de lanzamiento / 31 × 74 = 2294 celdas de Lambert\"], [\"Mision_Europa_congelada.script\", \"propaga la misión elegida / 3 propagadores, 21 tramos Propagate\"]]}]}, \"s11\": {\"title\": \"Crucero y fase joviana son dos problemas numéricos distintos\", \"notes\": \"(Rubén, 1:00) La misión mezcla dos problemas numéricos. En el crucero la órbita es una elipse heliocéntrica suave: la curvatura cambia poco y un Runge-Kutta de orden alto da pasos largos sin problema. En la fase joviana la órbita es excéntrica, con e entre 0,91 y 0,70: el perijove está a unos 7 radios de Júpiter y el apojove baja de 149 a 40. Con ese contraste el paso adecuado cambia en dos órdenes de magnitud, y en la llegada se pasa a 100 km de Europa.\\nAhí es donde un método de orden variable como GBS tiene sentido: sube de nivel cerca del perijove y da pasos largos lejos. Este reparto es un análisis nuestro: en GMAT hemos ejecutado la misión entera con un solo integrador cada vez, no uno por fase. En el problema de Kepler con e = 0,86, GBS llega a 4 por 10 a la menos 11 con unas 2900 evaluaciones, donde Dormand-Prince de orden 8 se queda en torno a 10 a la menos 6; está en la reserva.\", \"visuals\": [\"crucero_planta\", \"joviana_planta\"], \"blocks\": [{\"type\": \"comparison\", \"at\": \"\", \"items\": [[\"Crucero heliocéntrico\", \"Sol + Júpiter / elipse suave, 801 días / el paso apenas cambia\"], [\"! Fase joviana\", \"Júpiter + Sol (Europa en la llegada) / e de 0,91 a 0,70, perijove ≈ 7 RJ / el paso cambia en dos órdenes\"]]}, {\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text body paper at cols 1-12 rows 12-12\", \"Análisis: RK89 basta en el crucero; GBS aporta precisión en la fase joviana\"]]}]}, \"s12\": {\"title\": \"GBS reproduce la misión de RK89 en GMAT\", \"notes\": \"(Rubén, 1:00) Con el mismo script ejecutamos la misión con RK89, el integrador por defecto de GMAT, y con nuestro GBS. Las dos trayectorias son indistinguibles en la escena. Los Δv están fijados en el script, así que comparamos lo que sale de la propagación: los radios de perijove y apojove tras cada contacto coinciden en una parte en cien mil y el periodo final difiere en 8 segundos. Las dos acaban a unos 50 km de la v23, que es otra ejecución de RK89 y no la solución exacta, y a 107 km entre sí tras 288 días de órbita excéntrica. GBS da 200 pasos menos.\\nEsto valida el plugin dentro de GMAT. En coste pierde: tarda el doble. Mario, ¿cuánto cuesta cada uno?\", \"visuals\": [\"europa_rk89\", \"europa_gbs\"], \"blocks\": [{\"type\": \"table\", \"at\": \"cols 1-12 rows 7-12\", \"items\": [[\"\", \"RungeKutta89\", \"GBS (plugin)\"], [\"Pasos\", \"8075\", \"7876\"], [\"Diferencia final con la v23\", \"55,4 km\", \"51,7 km\"], [\"Periodo final\", \"14,1946 d\", \"14,1945 d\"], [\"Tiempo de GMAT\", \"2,4 s\", \"5,1 s\"]]}]}, \"s13\": {\"title\": \"En una órbita LEO, GBS es el propagador más rápido de GMAT\", \"notes\": \"(Mario, 1:00) Primero, lo que medimos dentro de GMAT. En la pestaña de esfuerzo computacional de la web lanzamos la misma órbita LEO, de 12 000 segundos, con cinco propagadores: nuestro GBS, los dos Runge-Kutta y los dos Prince-Dormand de GMAT.\\nGBS es el que menos pasos da, 83, frente a 123 de RK89 y 898 de Prince-Dormand 4(5), y el más rápido: 0,121 segundos frente a 0,136 de RK89 y 0,18 de los Prince-Dormand. Los cinco llegan a la misma deriva del semieje, 0,283 km, así que la precisión es la misma.\\nEn la misión a Europa, que ha contado Rubén, pasa lo contrario: GBS tarda el doble que RK89. Para entender por qué hay que mirar el coste por evaluación.\", \"visuals\": [\"leo_gmat\"], \"blocks\": [{\"type\": \"stat-row\", \"at\": \"cols 10-12\", \"items\": [[\"83\", \"pasos de GBS / frente a 123 de RK89\"], [\"0,121 s\", \"GBS / 0,136 s RK89 · 0,182 s PD78\"]]}]}, \"s14\": {\"title\": \"Hasta 10⁻¹¹ DOP853 gasta menos; por debajo, solo llega GBS\", \"notes\": \"(Mario, 1:00) Para ver el coste real usamos el diagrama trabajo-precisión: en horizontal, cuántas veces evaluamos el campo de fuerzas; en vertical, el error al cerrar una órbita de Kepler, que conocemos exactamente. Cuanto más abajo y a la izquierda, mejor.\\nRK4 de paso fijo es el más caro: 25 600 evaluaciones para un error de 10 a la menos 10. Dormand-Prince de orden 8 lo consigue con 806, treinta veces menos. GBS cuesta más que DOP853 hasta 10 a la menos 11, pero es el único que baja hasta 5 por 10 a la menos 14.\\nOjo con comparar umbrales: aquí el error es absoluto, de cierre en Kepler; la Accuracy de GMAT es una tolerancia relativa por paso. Nuestra explicación de las dos medidas de GMAT, que no hemos aislado con un experimento: en la LEO, suave, GBS da pasos largos y gana; en la misión a Europa cada maniobra corta la propagación y GBS tiene que volver a arrancar con pasos pequeños, de modo que paga su coste por paso sin aprovechar el orden alto. Datos del GBS de Python y de scipy, en presentacion/figuras/benchmarks.\", \"visuals\": [\"trabajo_evals\"], \"blocks\": [{\"type\": \"stat-row\", \"at\": \"cols 9-12\", \"items\": [[\"806\", \"evaluaciones DOP853 / error 10⁻¹⁰\"], [\"5·10⁻¹⁴\", \"GBS adaptativo / 4059 evaluaciones\"]]}]}, \"s15\": {\"title\": \"El porkchop baja de 33 minutos en GMAT a 0,19 s en GPU\", \"notes\": \"(Mario, 1:00) La misión es una sola trayectoria encadenada y no se puede repartir. El porkchop sí: 2294 celdas independientes, cada una una semilla de Lambert y una propagación.\\nEn GMAT, con una sola sesión, las 2294 celdas tardan 33 minutos. Con cuatro sesiones MCP a la vez bajan a 14, un 2,4. Si sacamos la física de GMAT y la escribimos nosotros, NumPy en un núcleo lo hace en menos de un segundo, y la GPU, con un kernel CUDA propio que asigna una trayectoria a cada hilo y ejecuta el mismo GBS, en 0,19 segundos. GPU y CPU dan el mismo resultado con un error relativo de 10 a la menos 8.\\nLa comparación con GMAT no es justa del todo: GMAT usa un modelo de fuerzas completo y arranca una sesión por lote. Lo que mide es cuánto se gana con un modelo más sencillo y en paralelo.\", \"visuals\": [\"par_porkchop\"], \"blocks\": [{\"type\": \"stat-row\", \"at\": \"rows 1-3\", \"items\": [[\"33,2 min\", \"GMAT, 1 núcleo\"], [\"14,0 min\", \"GMAT, 4 sesiones MCP\"], [\"0,19 s\", \"GPU, kernel CUDA\"]]}]}, \"s16\": {\"title\": \"Cuatro sesiones de GMAT aceleran 1,6 veces, lejos del ideal de 4\", \"notes\": \"(Mario, 1:00) Con 48 celdas medimos el escalado en CPU. Una sesión tarda 41,6 segundos; dos, 38,9; cuatro, 26,1. Un 1,6 con cuatro núcleos, cuando lo ideal sería 4: la eficiencia se queda en el 40 %.\\nLa razón es el coste fijo de cada sesión de GMAT: arrancar el proceso, cargar el script y las efemérides pesa tanto como propagar 12 celdas. Con el porkchop entero, 2294 celdas, ese coste se reparte mejor y el speedup sube a 2,4.\", \"visuals\": [\"par_cpu\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text body paper at cols 9-12 rows 5-8\", \"Arrancar GMAT y cargar las efemérides pesa como 12 celdas; con 2294 el speedup sube a 2,4\"]]}]}, \"s17\": {\"title\": \"El kernel CUDA es 312 veces más rápido que NumPy con 1,8·10⁵ trayectorias\", \"notes\": \"(Mario, 1:00) En la GPU probamos dos versiones. La vectorizada con CuPy es el mismo código que NumPy, pero lanza unos quince kernels por paso, y con pocas trayectorias pierde contra la CPU: 1,5 segundos frente a 0,92 con 2294. El kernel propio integra cada trayectoria entera en un único lanzamiento y gana desde el principio: 0,022 segundos con 2294 y 0,6 con 177 000, 312 veces menos que NumPy. Con 700 000 trayectorias tarda 2,4 segundos.\\nLa referencia de un núcleo es NumPy en Python, no C; contra un código compilado la ganancia sería menor. Nacho, la arquitectura.\", \"visuals\": [\"par_gpu\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text body paper at cols 1-12 rows 12-12\", \"Con CuPy la GPU pierde hasta 10⁴ trayectorias: lanza unos 15 kernels por paso\"]]}]}, \"s18\": {\"title\": \"El repositorio mantiene las tres capas de la PEI 1 alrededor de GMAT\", \"notes\": \"(Nacho, 1:20) El repositorio mantiene las tres capas de la PEI 1. space_physics es el problema: los dos scripts de GMAT que ha contado Rubén y kepler.py, que usamos para los tests y en la GPU. numerical_engine son las matemáticas: GBS.py y su versión en C++ compilada a DLL. gui_orchestrator es la conexión y el resultado: web_app.py, que es a la vez el servidor de la web y el cliente de GMAT, y la página, index.html y app.js.\\nLa regla es la misma que en la PEI 1: la física no sabe nada del integrador, el motor no sabe nada de la interfaz, y la web solo recibe datos ya calculados. Por eso pudimos cambiar el integrador dentro de GMAT sin tocar ni los scripts ni la web.\\nAlrededor de las tres capas están los estudios, que reutilizan sus funciones: propagacion_gpu.py importa richardson_extrapolation de GBS.py y F_kepler de kepler.py; la paralelización en CPU y comparativa.py llaman al cliente de GMAT de web_app.py. Esa es la dependencia que queda por limpiar: el cliente de GMAT vive en el mismo fichero que el servidor de la web.\", \"visuals\": [\"arquitectura\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption muted at cols 1-12 rows 12-12\", \"Pendiente: el cliente de GMAT comparte fichero con el servidor de la web\"]]}]}, \"s19\": {\"title\": \"Una evaluación recorre cinco funciones, del .script a la web\", \"notes\": \"(Nacho, 1:40) Seguimos una evaluación, función a función. Al pulsar «Ejecutar en GMAT», app.js llama al servidor, y simular_mision_europa lee el .script de space_physics. preparar_script cambia sobre una copia en memoria el tipo de los tres propagadores, lleva los reports a una carpeta temporal sin tildes y añade un report para la escena 3D. ejecutar_script_gmat abre una sesión MCP, carga el script, lo valida y lo ejecuta; GMAT ha cargado GBS.dll al arrancar y propaga cada tramo con él. procesar_mision_europa lee los reports y calcula los contactos con Europa, los Δv y la diferencia con la versión de referencia. guardar_cache lo escribe en JSON y app.js lo dibuja.\\nLa segunda vez que pedís la misma misión con el mismo integrador, la web la muestra al instante desde ese JSON, sin volver a llamar a GMAT.\", \"visuals\": [], \"blocks\": [{\"type\": \"process\", \"at\": \"\", \"items\": [[\"simular_mision_europa\", \"lee el .script\"], [\"preparar_script\", \"Prop.Type y rutas\"], [\"ejecutar_script_gmat\", \"sesión MCP con GBS.dll\"], [\"procesar_mision_europa\", \"contactos, Δv, error\"], [\"guardar_cache\", \"JSON que dibuja app.js\"]]}]}, \"s20\": {\"title\": \"La web reúne GMAT, GBS y los resultados en una pantalla\", \"notes\": \"(Nacho, 1:20) Esta es la herramienta completa. Arriba se elige el propagador y se ejecuta en GMAT; en el centro, la escena 3D con la sonda y Europa; a la derecha, los contactos, los indicadores de la campaña y la distancia a Júpiter frente al tiempo.\\nHemos programado GBS, lo hemos llevado a C++ dentro de GMAT, hemos comprobado que reproduce la misión de RK89 y hemos medido cuándo compensa y cuánto se gana paralelizando. Los siguientes pasos son ejecutar en GMAT cada fase con su integrador y separar el cliente de GMAT de la web. Gracias; si queréis, os la enseñamos en directo.\", \"visuals\": [\"europa_pantalla\"], \"blocks\": []}, \"s21\": {\"title\": \"Preguntas\", \"notes\": \"Preguntas probables y quién responde. Por qué potencias pares (Nacho); por qué GBS tarda más en GMAT si da menos pasos (Mario: más evaluaciones de F por paso); por qué no hay un integrador por fase (Rubén: análisis, ver R3); por qué la GPU gana tanto (Mario: base NumPy y modelo de Kepler, ver R2); por qué GBS gana en LEO y pierde en Europa (Mario: maniobras y tramos que reinician el paso).\", \"visuals\": [\"menu\"], \"blocks\": []}, \"s22\": {\"title\": \"Richardson en forma baricéntrica\", \"notes\": \"Reserva. La forma baricéntrica evalúa en x = 0 el polinomio interpolador de Lagrange de los resultados Uⱼ frente a xⱼ = hⱼ². Da lo mismo que la diagonal del tableau de Neville, sin guardar la tabla. En el código, xⱼ = (hⱼ/H)² = 1/(4Nⱼ²); escalar las x no cambia los pesos normalizados. GBS.py líneas 32-48; GBS.hpp líneas 37-60.\", \"visuals\": [\"richardson_completa\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption accent at cols 1-12 rows 1-1\", \"R · RESERVA\"]]}]}, \"s23\": {\"title\": \"Lo que limitan las medidas de coste\", \"notes\": \"Reserva. Fuentes: esfuerzo_computacional/resultados/bench_leo.json, tests/resultados/benchmark_gmat.csv y benchmark_gpu.csv, y presentacion/figuras/benchmarks/benchmark_precision.csv. Hardware: Intel i7-11390H (4 núcleos, 8 hilos) y RTX 3050 Laptop 4 GB en float64.\", \"visuals\": [], \"blocks\": [{\"type\": \"card-grid\", \"at\": \"\", \"items\": [[\"GMAT ≠ NumPy\", \"GMAT con modelo de fuerzas completo / NumPy y GPU con Kepler\"], [\"Un núcleo = NumPy\", \"contra C la GPU ganaría menos\"], [\"Kepler ≠ misión\", \"umbral absoluto en Python / Accuracy relativa en GMAT\"], [\"GBS fijo, 40 pasos\", \"curva conservadora / sin optimizar\"]]}, {\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption accent at cols 1-12 rows 1-1\", \"R · RESERVA\"]]}]}, \"s24\": {\"title\": \"Con e = 0,86, GBS baja a 4·10⁻¹¹ donde DOP853 se queda en 10⁻⁶\", \"notes\": \"Reserva. Con tolerancia 10⁻⁹ y e = 0,86, GBS da un error de cierre de 3,8·10⁻¹¹ con 2928 evaluaciones de F (sin contar las del jacobiano); DOP853 se queda en torno a 10⁻⁶ con un número parecido. La tolerancia no significa lo mismo en GBS.py y en scipy. Experimento en Python, no en GMAT.\", \"visuals\": [\"kepler_e086\"], \"blocks\": [{\"type\": \"freeform\", \"at\": \"\", \"items\": [[\"text caption accent at cols 1-12 rows 1-1\", \"R · RESERVA\"]]}]}}");
const A = JSON.parse("{\"img\": {\"logo_muse\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\.slides\\\\assets\\\\logo_muse.png\", \"pw\": 340, \"ph\": 150}, \"logo_muse_claro\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\.slides\\\\assets\\\\logo_muse_claro.png\", \"pw\": 340, \"ph\": 150}, \"logos_header\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\.slides\\\\assets\\\\logos_header.png\", \"pw\": 1314, \"ph\": 240}, \"logos_header_claro\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\.slides\\\\assets\\\\logos_header_claro.png\", \"pw\": 971, \"ph\": 160}, \"arquitectura\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\arquitectura.png\", \"pw\": 2520, \"ph\": 1320}, \"barra_superior\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\barra_superior.png\", \"pw\": 2560, \"ph\": 200}, \"crucero_planta\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\crucero_planta.png\", \"pw\": 2560, \"ph\": 1759}, \"europa_gbs\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\europa_gbs.png\", \"pw\": 2560, \"ph\": 1759}, \"europa_gmat\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\europa_gmat.png\", \"pw\": 2560, \"ph\": 773}, \"europa_pantalla\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\europa_pantalla.png\", \"pw\": 2560, \"ph\": 1440}, \"europa_rk89\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\europa_rk89.png\", \"pw\": 2560, \"ph\": 1759}, \"gbs_niveles\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\gbs_niveles.png\", \"pw\": 2200, \"ph\": 840}, \"joviana_planta\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\joviana_planta.png\", \"pw\": 2560, \"ph\": 1759}, \"kepler_e086\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\kepler_e086.png\", \"pw\": 2200, \"ph\": 900}, \"leo_gmat\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\leo_gmat.png\", \"pw\": 2560, \"ph\": 945}, \"menu\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\menu.png\", \"pw\": 2560, \"ph\": 1440}, \"par_cpu\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\par_cpu.png\", \"pw\": 2560, \"ph\": 993}, \"par_gpu\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\par_gpu.png\", \"pw\": 1550, \"ph\": 775}, \"par_porkchop\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\par_porkchop.png\", \"pw\": 2560, \"ph\": 514}, \"paralelizacion\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\paralelizacion.png\", \"pw\": 2520, \"ph\": 1320}, \"porkchop\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\porkchop.png\", \"pw\": 1118, \"ph\": 962}, \"speedup\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\speedup.png\", \"pw\": 1600, \"ph\": 1000}, \"tiempo_n\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\tiempo_n.png\", \"pw\": 1600, \"ph\": 1000}, \"trabajo_evals\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\trabajo_evals.png\", \"pw\": 1600, \"ph\": 1000}, \"trabajo_tiempo\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\trabajo_tiempo.png\", \"pw\": 1600, \"ph\": 1000}, \"transferencia_visor\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\transferencia_visor.png\", \"pw\": 2560, \"ph\": 1759}}, \"video\": {\"tour_europa\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\tour_europa.poster.jpg\", \"pw\": 1280, \"ph\": 882, \"mp4\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\tour_europa.mp4\"}, \"transferencia\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\transferencia.poster.jpg\", \"pw\": 1280, \"ph\": 882, \"mp4\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\transferencia.mp4\"}}, \"eq\": {\"gragg\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\eq\\\\gragg.png\", \"w\": 5.1445, \"h\": 1.5209}, \"gragg_par\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\eq\\\\gragg_par.png\", \"w\": 5.0765, \"h\": 0.319}, \"richardson\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\eq\\\\richardson.png\", \"w\": 2.5091, \"h\": 2.2231}, \"paso\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\eq\\\\paso.png\", \"w\": 3.1178, \"h\": 1.2039}, \"richardson_completa\": {\"path\": \"C:\\\\Users\\\\igper\\\\OneDrive - Universidad Politécnica de Madrid\\\\Escritorio\\\\MUSE_1º\\\\AMPLIACIÓN DE MATEMÁTICAS 1\\\\RIM-AmpliacionMatematicas-PEI1\\\\pei2completo\\\\presentacion\\\\assets\\\\eq\\\\richardson_completa.png\", \"w\": 7.6592, \"h\": 1.9898}}}");

// ===================================================================== MUSE chrome
const DARK = true;
const W = T.slide.w, H = T.slide.h, MX = T.margins.x, CW = W - 2 * MX, R = W - MX;
const K = T.colours, F = T.fonts, S = T.scale, P = T.palette;
const BG = DARK ? K.ink : K.paper;
const FG = DARK ? K.paper : K.ink;
const Y_EYEBROW = 0.6, Y_RULE = 1.16, Y_TITLE = 1.28, Y_BODY = 2.1, Y_FOOT = 6.55;

function txt(s, body, o) {
  s.addText(body, Object.assign({ margin: 0, fontFace: F.body, color: FG, fontSize: S.body, valign: "top" }, o));
}
function run(t, o) { return { text: t, options: Object.assign({ fontFace: F.body }, o || {}) }; }
function two(n) { return (n < 10 ? "0" : "") + n; }
function card(s, x, y, w, h, name, strong) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12,
    fill: { color: K.paper, transparency: strong ? 92 : 95 },
    line: { color: strong ? K.accent : K.paper, transparency: strong ? 30 : 86, width: strong ? 1.25 : 0.75 },
    objectName: name || "deco-card" });
}
function logos(s) {
  const im = A.img["logos_header_claro"];
  const h = 0.3, w = h * im.pw / im.ph;
  s.addImage({ path: im.path, x: R - w, y: Y_EYEBROW, w, h, objectName: "deco-logos", altText: "UPM, ETSIAE e IDR" });
}
function header(s, eyebrow, part) {
  const runs = [];
  if (part) runs.push(run(part + "   ", { color: K.accent, bold: true }));
  runs.push(run(eyebrow.toUpperCase(), { color: K.muted, bold: false }));
  txt(s, runs, { x: MX, y: Y_EYEBROW, w: 8.6, h: 0.32, fontSize: S.caption, valign: "middle", charSpacing: 1.6,
    objectName: "deco-eyebrow" });
  logos(s);
}
function title(s, text) {
  txt(s, text, { x: MX, y: Y_TITLE, w: CW, h: 0.55, fontFace: F.heading, fontSize: S.title, valign: "middle",
    fit: "shrink", objectName: "slides-lead:Title" });
}
function footer(s, n) {
  txt(s, two(n), { x: R - 0.7, y: Y_FOOT, w: 0.7, h: 0.3, fontSize: S.caption, color: K.muted, align: "right",
    valign: "middle", objectName: "deco-number" });
}
function closing(s, label, message, y, field) {
  txt(s, [run(label + ": ", { color: K.accent, bold: true }), run(message, { color: FG })],
    { x: MX, y: y || 5.95, w: CW, h: 0.4, valign: "middle", objectName: "slides-field:" + (field || "Block") });
}
function evidence(n, eyebrow, titleText, part) {
  const s = pres.addSlide();
  s.background = { color: BG };
  header(s, eyebrow, part);
  title(s, titleText);
  footer(s, n);
  return s;
}
function image(s, key, x, y, w, h, cover, name) {
  const im = A.img[key] || A.video[key];
  if (!im) throw new Error("missing image " + key + " (run inject_assets.py)");
  const ar = im.pw / im.ph;
  if (cover) {
    const box = w / h, iw = ar > box ? h * ar : w, ih = ar > box ? h : w / ar;
    s.addImage({ path: im.path, x, y, w: iw, h: ih, sizing: { type: "cover", w, h },
      objectName: name || ("deco-img-" + key), altText: key });
    return { w, h };
  }
  let iw = w, ih = w / ar;
  if (ih > h) { ih = h; iw = h * ar; }
  s.addImage({ path: im.path, x, y, w: iw, h: ih, objectName: name || ("deco-img-" + key), altText: key });
  return { w: iw, h: ih };
}
// Imagen centrada en una caja (contain).
function imageC(s, key, x, y, w, h) {
  const im = A.img[key];
  if (!im) throw new Error("missing image " + key);
  const ar = im.pw / im.ph;
  let iw = w, ih = w / ar;
  if (ih > h) { ih = h; iw = h * ar; }
  return image(s, key, x + (w - iw) / 2, y + (h - ih) / 2, iw, ih);
}
function video(s, key, x, y, w, h) {
  if (!A.video[key]) throw new Error("missing video " + key + " (run inject_assets.py)");
  return image(s, key, x, y, w, h, true, "video:" + key);
}
function eq(s, key, x, y, scale, maxW) {
  const e = A.eq[key];
  if (!e) throw new Error("missing equation " + key + " (run latex_eq.py and inject_assets.py)");
  let k = scale || 1;
  if (maxW && e.w * k > maxW) k = maxW / e.w;
  s.addImage({ path: e.path, x, y, w: e.w * k, h: e.h * k, objectName: "deco-eq-" + key, altText: key });
  return { w: e.w * k, h: e.h * k };
}
function eqC(s, key, cx, y, scale, maxW) {
  const e = A.eq[key];
  let k = scale || 1;
  if (maxW && e.w * k > maxW) k = maxW / e.w;
  return eq(s, key, cx - e.w * k / 2, y, k);
}
// ================================================================= end MUSE chrome

// ---- helpers de contenido
function sl(n) { const s = C["s" + n]; if (!s) throw new Error("missing slide " + n + " in C"); return s; }
function blk(n, i) { return sl(n).blocks[i]; }
function items(n, i) { return blk(n, i).items.map((it) => it.map((c) => c.replace(/^!\s*/, ""))); }
function lead(n, i) { return blk(n, i).items.map((it) => /^!/.test(it[0])); }
function ftext(n, i) { const it = blk(n, i).items; return it[it.length - 1][it[it.length - 1].length - 1]; }
function br(t) { return (t || "").split(" / ").join("\n"); }
function notes(s, n) { s.addNotes(sl(n).notes); }

function dot(s, x, y, d, color, name) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { color, width: 0 }, objectName: name || "deco-dot" });
}
function num(s, x, y, n) {
  s.addText(String(n), { shape: pres.shapes.OVAL, x, y, w: 0.46, h: 0.46, margin: 0, align: "center", valign: "middle",
    bold: true, color: K.paper, fontFace: F.body, fontSize: S.body, fill: { color: K.accent }, line: { color: K.accent, width: 0 },
    objectName: "deco-num-" + n });
}
function arrowH(s, x1, x2, y, color) {
  s.addShape(pres.shapes.LINE, { x: x1, y, w: x2 - x1, h: 0,
    line: { color: color || K.muted, width: 1.5, endArrowType: "triangle" }, objectName: "deco-arrow" });
}
// Proceso horizontal: cajas de cristal iguales, numeradas, con flechas entre ellas.
function proceso(s, its, y, h, numbered, x0, wTot) {
  const n = its.length, gap = 0.42, X0 = x0 === undefined ? MX : x0, WT = wTot || CW;
  const w = (WT - gap * (n - 1)) / n;
  const maxL = Math.max(...its.map(it => it[0].length)), fs = maxL * 0.18 * (S.h1 / 24) > w - 0.4 ? S.body : S.h1;
  its.forEach((it, i) => {
    const x = X0 + i * (w + gap);
    card(s, x, y, w, h, "deco-step-" + (i + 1));
    let ty = y + 0.22;
    if (numbered !== false) { num(s, x + 0.2, ty, i + 1); ty += 0.62; }
    txt(s, it[0], { x: x + 0.2, y: ty, w: w - 0.4, h: 0.45, fontSize: fs, bold: true,
      objectName: "slides-field:Block" });
    if (it[1]) txt(s, br(it[1]), { x: x + 0.2, y: ty + 0.55, w: w - 0.4, h: h - (ty - y) - 0.7, color: K.muted,
      fontSize: S.body, objectName: "slides-field:Block" });
    if (i < n - 1) arrowH(s, x + w + 0.06, x + w + gap - 0.06, y + h / 2);
  });
}
// Cifra: valor grande en acento y etiqueta en gris debajo.
function stat(s, x, y, w, value, label) {
  txt(s, value, { x, y, w, h: 0.6, fontFace: F.heading, fontSize: S.h1, color: K.accent, valign: "middle",
    fit: "shrink", objectName: "slides-field:Block" });
  txt(s, br(label), { x, y: y + 0.66, w, h: 0.62, fontSize: S.caption, color: K.muted, objectName: "slides-field:Block" });
}
function statsV(s, n, bi, x, y, w, step) {
  items(n, bi).forEach((it, i) => stat(s, x, y + i * (step || 1.55), w, it[0], it[1]));
}

const BODY_TOP = 2.15, BODY_BOT = 6.3;

// ===================================================================== 1 · portada
(function () {
  const n = 1, d = sl(n), s = pres.addSlide();
  s.background = { color: K.ink };
  video(s, "tour_europa", 6.55, 0, W - 6.55, H);
  const lm = A.img["logo_muse_claro"];
  s.addImage({ path: lm.path, x: MX, y: 0.6, w: 0.5 * lm.pw / lm.ph, h: 0.5, objectName: "deco-logo-muse", altText: "MUSE" });
  const ff = blk(n, 0).items.map((it) => it[it.length - 1]);
  txt(s, ff[0], { x: MX, y: 1.55, w: 5.7, h: 0.32, fontSize: S.caption, color: K.accent, bold: true, charSpacing: 1.6,
    valign: "middle", objectName: "slides-field:Block" });
  txt(s, d.title, { x: MX, y: 1.95, w: 5.9, h: 2.7, fontFace: F.heading, fontSize: S.display, valign: "top",
    objectName: "slides-lead:Title" });
  for (let i = 0; i < 5; i++) {
    const m = ff[2 + i].match(/^(\d)\s+(.*?)\s+·\s+(.*)$/);
    txt(s, [run(m[1] + "   ", { color: K.accent, bold: true, fontSize: S.body }),
            run(m[2], { color: K.paper, bold: true, fontSize: S.body }),
            run("   " + m[3], { color: K.muted, fontSize: S.caption })],
      { x: MX, y: 4.66 + i * 0.33, w: 5.75, h: 0.31, valign: "middle", objectName: "slides-field:Block" });
  }
  txt(s, ff[7], { x: MX, y: 6.36, w: 3.2, h: 0.3, fontSize: S.caption, color: K.muted, valign: "middle",
    objectName: "slides-field:Block" });
  const lh = A.img["logos_header_claro"], hh = 0.3;
  s.addImage({ path: lh.path, x: MX, y: 6.76, w: hh * lh.pw / lh.ph, h: hh, objectName: "deco-logos", altText: "UPM, ETSIAE e IDR" });
  notes(s, n);
})();

// ===================================================================== 2 · planteamiento
(function () {
  const n = 2, d = sl(n), s = evidence(n, "Planteamiento", d.title);
  image(s, "transferencia_visor", MX, BODY_TOP, 6.5, BODY_BOT - BODY_TOP, true);
  items(n, 0).forEach((it, i) => {
    const y = 2.2 + i * 0.82;
    num(s, 7.6, y + 0.02, i + 1);
    txt(s, it[0], { x: 8.3, y, w: 4.43, h: 0.45, fontSize: S.h1, bold: true, valign: "middle", objectName: "slides-field:Block" });
    txt(s, it[1], { x: 8.3, y: y + 0.45, w: 4.43, h: 0.32, fontSize: S.body, color: K.muted, objectName: "slides-field:Block" });
  });
  notes(s, n);
})();

// ===================================================================== 3 · Gragg
(function () {
  const n = 3, d = sl(n), s = evidence(n, "Método GBS", d.title, "1");
  const e1 = eqC(s, "gragg", W / 2, 2.25, 1.15);
  const py = 2.25 + e1.h + 0.35;
  card(s, W / 2 - 3.6, py, 7.2, 0.95, "deco-card-key", true);
  eqC(s, "gragg_par", W / 2, py + (0.95 - A.eq["gragg_par"].h * 1.15) / 2, 1.15);
  txt(s, ftext(n, 0), { x: MX, y: py + 1.3, w: CW, h: 0.32, fontSize: S.caption, color: K.accent, bold: true,
    align: "center", charSpacing: 1.6, valign: "middle", objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 4 · Richardson
(function () {
  const n = 4, d = sl(n), s = evidence(n, "Método GBS", d.title, "1");
  const rows = items(n, 0), lx = MX + 0.1, cw = [0.8, 1.25, 1.25, 1.25, 1.25], rh = 0.66, ty = 2.45;
  card(s, MX, ty - 0.15, cw.reduce((a, b) => a + b) + 0.2, rh * rows.length + 0.3, "deco-card-tableau");
  let x = lx;
  cw.forEach((w, ci) => {
    const runs = rows.map((r, ri) => {
      const head = ri === 0, diag = !head && ci === ri, c = (r[ci] || "").replace(/\|/g, "").trim() || " ";
      return run(c, { breakLine: ri < rows.length - 1, bold: diag, fontSize: head ? S.caption : S.body,
        color: head || ci === 0 ? K.muted : (diag ? K.accent : K.paper) });
    });
    txt(s, runs, { x, y: ty, w, h: rh * rows.length, align: "center", valign: "top", lineSpacing: rh * 72,
      objectName: "slides-field:Block" });
    x += w;
  });
  txt(s, "diagonal: lo que devuelve el código", { x: lx, y: ty + rh * rows.length + 0.3, w: 5.8, h: 0.32,
    fontSize: S.caption, color: K.accent, valign: "middle", objectName: "deco-caption-tableau" });
  eq(s, "richardson", 7.9, 2.4, 1.25);
  notes(s, n);
})();

// ===================================================================== 5 · adaptatividad
(function () {
  const n = 5, d = sl(n), s = evidence(n, "Método GBS", d.title, "1");
  imageC(s, "gbs_niveles", MX, 2.3, 8.3, 3.9);
  eq(s, "paso", 9.2, 2.3, 1.0, 3.5);
  statsV(s, n, 0, 9.2, 3.85, 3.5, 1.3);
  notes(s, n);
})();

// ===================================================================== 6 · MCP
(function () {
  const n = 6, d = sl(n), s = evidence(n, "GMAT y C++", d.title, "2");
  proceso(s, items(n, 0), 2.5, 2.35);
  txt(s, ftext(n, 1), { x: MX, y: 5.3, w: CW, h: 0.34, fontSize: S.body, color: K.muted, align: "center",
    valign: "middle", objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 7 · C++ / DLL
(function () {
  const n = 7, d = sl(n), s = evidence(n, "GMAT y C++", d.title, "2");
  proceso(s, items(n, 0), 2.2, 1.55, false);
  const b = blk(n, 1).items, cap = b[1][b[1].length - 1], code = b[2][b[2].length - 1];
  card(s, MX, 4.1, CW, 2.15, "deco-card-code");
  txt(s, cap, { x: MX + 0.3, y: 4.25, w: 6, h: 0.3, fontSize: S.caption, color: K.muted, valign: "middle",
    objectName: "slides-field:Block" });
  const lines = code.replace(/^extern "C" \{\s*/, "").replace(/\s*\}\s*$/, "").split(" · ");
  const runs = [run('extern "C" {', { color: K.accent, bold: true, breakLine: true })];
  lines.forEach((l) => runs.push(run("    " + l, { color: K.paper, breakLine: true })));
  runs.push(run("}", { color: K.accent, bold: true }));
  txt(s, runs, { x: MX + 0.3, y: 4.65, w: CW - 0.6, h: 1.5, fontSize: S.body, objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 8 · Prop.Type = GBS
(function () {
  const n = 8, d = sl(n), s = evidence(n, "GMAT y C++", d.title, "2");
  image(s, "barra_superior", MX, 2.25, CW, 0.8);
  proceso(s, items(n, 0), 3.45, 2.6);
  notes(s, n);
})();

// ===================================================================== 9 · misión
(function () {
  const n = 9, d = sl(n), s = evidence(n, "Misión", d.title, "3");
  video(s, "transferencia", MX, BODY_TOP, 6.9, BODY_BOT - BODY_TOP);
  const its = items(n, 0), ld = lead(n, 0), x = 8.0, y0 = 2.3, step = 0.82;
  s.addShape(pres.shapes.LINE, { x: x + 0.09, y: y0 + 0.1, w: 0, h: step * (its.length - 1),
    line: { color: K.muted, width: 1, transparency: 40 }, objectName: "deco-rail" });
  its.forEach((it, i) => {
    const y = y0 + i * step;
    dot(s, x, y + 0.01, 0.18, ld[i] ? K.accent : K.muted, "deco-milestone-" + (i + 1));
    txt(s, it[0], { x: x + 0.4, y: y - 0.06, w: 4.3, h: 0.3, fontSize: S.caption, color: ld[i] ? K.accent : K.muted,
      bold: ld[i], valign: "middle", objectName: "slides-field:Block" });
    txt(s, it[1], { x: x + 0.4, y: y + 0.24, w: 4.3, h: 0.36, fontSize: S.body, color: K.paper, bold: ld[i],
      valign: "middle", objectName: "slides-field:Block" });
  });
  notes(s, n);
})();

// ===================================================================== 10 · scripts
(function () {
  const n = 10, d = sl(n), s = evidence(n, "Misión", d.title, "3");
  items(n, 0).forEach((it, i) => {
    const y = 2.25 + i * 2.05;
    card(s, MX, y, 6.0, 1.85, "deco-card-script-" + (i + 1));
    txt(s, it[0], { x: MX + 0.25, y: y + 0.22, w: 5.5, h: 0.42, fontSize: S.h1, bold: true, fit: "shrink",
      valign: "middle", objectName: "slides-field:Block" });
    txt(s, br(it[1]), { x: MX + 0.25, y: y + 0.78, w: 5.5, h: 0.85, fontSize: S.body, color: K.muted,
      objectName: "slides-field:Block" });
  });
  imageC(s, "porkchop", 7.0, BODY_TOP, R - 7.0, BODY_BOT - BODY_TOP);
  notes(s, n);
})();

// ===================================================================== 11 · dos regímenes
(function () {
  const n = 11, d = sl(n), s = evidence(n, "Misión", d.title, "3");
  const its = items(n, 0), ld = lead(n, 0), keys = ["crucero_planta", "joviana_planta"], w = 5.9;
  its.forEach((it, i) => {
    const x = MX + i * (w + 0.33);
    card(s, x, 2.05, w, 3.85, "deco-card-regimen-" + (i + 1), ld[i]);
    image(s, keys[i], x + 0.1, 2.15, w - 0.2, 2.05, true);
    txt(s, it[0], { x: x + 0.1, y: 4.3, w: w - 0.2, h: 0.42, fontSize: S.h1, bold: true, color: ld[i] ? K.accent : K.paper,
      valign: "middle", objectName: "slides-field:Block" });
    txt(s, br(it[1]), { x: x + 0.1, y: 4.78, w: w - 0.2, h: 1.05, fontSize: S.body, color: K.muted,
      objectName: "slides-field:Block" });
  });
  const c = ftext(n, 1), k = c.indexOf(":");
  closing(s, c.slice(0, k), c.slice(k + 1).trim(), 6.02);
  notes(s, n);
})();

// ===================================================================== 12 · RK89 frente a GBS
(function () {
  const n = 12, d = sl(n), s = evidence(n, "Misión", d.title, "3");
  const rows = items(n, 0), cw = [4.53, 3.8, 3.8], y0 = 4.3, rh = 0.38;
  image(s, "europa_rk89", MX + cw[0], 2.1, cw[1] - 0.15, 2.0, true);
  image(s, "europa_gbs", MX + cw[0] + cw[1], 2.1, cw[2] - 0.15, 2.0, true);
  rows.forEach((r, ri) => {
    let x = MX;
    if (ri > 0) s.addShape(pres.shapes.LINE, { x: MX, y: y0 + ri * rh, w: CW, h: 0,
      line: { color: K.paper, transparency: 85, width: 0.75 }, objectName: "deco-row-rule" });
    r.forEach((c, ci) => {
      if (c) txt(s, c, { x: x + (ci ? 0 : 0.05), y: y0 + ri * rh, w: cw[ci] - 0.15, h: rh, valign: "middle",
        fontSize: ri === 0 ? S.caption : S.body, color: ri === 0 || ci === 0 ? K.muted : K.paper,
        bold: ri === 0, objectName: "slides-field:Block" });
      x += cw[ci];
    });
  });
  notes(s, n);
})();

// ===================================================================== 13 · LEO en GMAT
(function () {
  const n = 13, d = sl(n), s = evidence(n, "Coste y paralelización", d.title, "4");
  imageC(s, "leo_gmat", MX, BODY_TOP, 9.25, BODY_BOT - BODY_TOP);
  statsV(s, n, 0, 10.2, 2.6, R - 10.2, 1.7);
  notes(s, n);
})();

// ===================================================================== 14 · trabajo-precisión
(function () {
  const n = 14, d = sl(n), s = evidence(n, "Coste y paralelización", d.title, "4");
  imageC(s, "trabajo_evals", MX, BODY_TOP, 7.2, BODY_BOT - BODY_TOP);
  statsV(s, n, 0, 8.6, 2.6, R - 8.6, 1.7);
  notes(s, n);
})();

// ===================================================================== 15 · porkchop en cuatro backends
(function () {
  const n = 15, d = sl(n), s = evidence(n, "Coste y paralelización", d.title, "4");
  const its = items(n, 0), w = CW / its.length;
  its.forEach((it, i) => stat(s, MX + i * w, 2.15, w - 0.3, it[0], it[1]));
  imageC(s, "par_porkchop", MX, 3.55, CW, BODY_BOT - 3.55);
  notes(s, n);
})();

// ===================================================================== 16 · escalado CPU
(function () {
  const n = 16, d = sl(n), s = evidence(n, "Coste y paralelización", d.title, "4");
  imageC(s, "par_cpu", MX, BODY_TOP, 8.3, BODY_BOT - BODY_TOP);
  txt(s, ftext(n, 0), { x: 9.3, y: 3.3, w: R - 9.3, h: 1.6, fontSize: S.body, color: K.paper, valign: "middle",
    objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 17 · escalado GPU
(function () {
  const n = 17, d = sl(n), s = evidence(n, "Coste y paralelización", d.title, "4");
  imageC(s, "par_gpu", MX, BODY_TOP, 8.3, BODY_BOT - BODY_TOP);
  txt(s, ftext(n, 0), { x: 9.3, y: 3.3, w: R - 9.3, h: 1.6, fontSize: S.body, color: K.paper, valign: "middle",
    objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 18 · arquitectura
(function () {
  const n = 18, d = sl(n), s = evidence(n, "Arquitectura", d.title, "5");
  imageC(s, "arquitectura", MX, 2.0, CW, 3.95);
  txt(s, ftext(n, 0), { x: MX, y: 6.1, w: CW, h: 0.35, fontSize: S.caption, color: K.muted, align: "center",
    objectName: "slides-field:Block" });
  notes(s, n);
})();

// ===================================================================== 19 · una evaluación
(function () {
  const n = 19, d = sl(n), s = evidence(n, "Arquitectura", d.title, "5");
  items(n, 0).forEach((it, i) => {
    const y = 2.25 + i * 0.8;
    num(s, MX, y + 0.05, i + 1);
    txt(s, it[0], { x: MX + 0.75, y, w: 5.6, h: 0.56, fontSize: S.h1, bold: true, valign: "middle", objectName: "slides-field:Block" });
    txt(s, it[1], { x: 7.0, y, w: R - 7.0, h: 0.56, fontSize: S.body, color: K.muted, valign: "middle", objectName: "slides-field:Block" });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: MX + 0.75, y: y + 0.68, w: CW - 0.75, h: 0,
      line: { color: K.paper, transparency: 85, width: 0.75 }, objectName: "deco-row-rule" });
  });
  notes(s, n);
})();

// ===================================================================== 20 · la web
(function () {
  const n = 20, d = sl(n), s = evidence(n, "Arquitectura", d.title, "5");
  imageC(s, "europa_pantalla", MX, 2.0, CW, 4.4);
  notes(s, n);
})();

// ===================================================================== 21 · preguntas
(function () {
  const n = 21, d = sl(n), s = pres.addSlide();
  s.background = { color: K.ink };
  imageC(s, "menu", 5.6, 1.3, R - 5.6, 5.0);
  txt(s, d.title, { x: MX, y: 3.2, w: 4.7, h: 1.0, fontFace: F.heading, fontSize: S.display, valign: "middle",
    objectName: "slides-lead:Title" });
  logos(s);
  footer(s, n);
  notes(s, n);
})();

// ===================================================================== 22-24 · reserva
(function () {
  let n = 22, d = sl(n), s = evidence(n, "Reserva", d.title, "R");
  eqC(s, "richardson_completa", W / 2, 2.6, 1.3, CW);
  notes(s, n);

  n = 23; d = sl(n); s = evidence(n, "Reserva", d.title, "R");
  items(n, 0).forEach((it, i) => {
    const x = MX + (i % 2) * 6.2, y = 2.2 + Math.floor(i / 2) * 2.05;
    card(s, x, y, 5.93, 1.85, "deco-card-limite-" + (i + 1));
    txt(s, it[0], { x: x + 0.25, y: y + 0.22, w: 5.4, h: 0.42, fontSize: S.h1, bold: true, valign: "middle",
      objectName: "slides-field:Block" });
    txt(s, br(it[1]), { x: x + 0.25, y: y + 0.78, w: 5.4, h: 0.85, fontSize: S.body, color: K.muted,
      objectName: "slides-field:Block" });
  });
  notes(s, n);

  n = 24; d = sl(n); s = evidence(n, "Reserva", d.title, "R");
  imageC(s, "kepler_e086", MX, BODY_TOP, CW, BODY_BOT - BODY_TOP);
  notes(s, n);
})();

pres.writeFile({ fileName: outPath }).then(() => console.log("wrote " + outPath));
