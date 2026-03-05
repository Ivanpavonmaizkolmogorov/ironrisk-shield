# Instrucciones de Instalación: IronRisk Spy (MT5)

Para que el robot espía pueda vigilar tu cuenta y comunicarse con Telegram a través de tu servidor Python en la nube, debes seguir estos pasos. ¡Hemos simplificado el proceso al máximo!

## Paso 1: Instalar el Expert Advisor
1. Abre MetaTrader 5 y pulsa `F4` para abrir MetaEditor.
2. Copia el archivo `IronRisk_Spy.mq5` dentro de la carpeta `MQL5/Experts/` de tu terminal (puedes crear una subcarpeta llamada `IronRisk` si quieres ser ordenado).
3. Abre el archivo en MetaEditor y pulsa `F7` (o el botón "Compilar" situado arriba as la izquierda). 
4. Si todo ha ido bien, en la pestaña "Errores" de abajo pondrá `0 errors, 0 warnings` y se habrá generado el ejecutable (`IronRisk_Spy.ex5`).

## Paso 2: Arrancar el Centinela (Con Permiso DLL)
Este robot utiliza las librerías nativas de internet de Windows (`wininet.dll`) para comunicarse con IronRisk Shield de forma invisible, sin que tengas que añadir manualmente ninguna URL a la lista blanca del terminal.

1. Asegúrate de que tu servidor Python (el SaaS) está arrancado.
2. En MetaTrader 5, asegúrate de que el botón **"Algo Trading"** (Auto Trading) está pulsado y se muestra en color **verde** en la barra superior.
3. Arrastra `IronRisk_Spy` desde tu panel "Navegador" hacia cualquier gráfico abierto.
4. **⚠️ SÚPER IMPORTANTE**: Ve a la pestaña **Común** y asegúrate de **MARCAR LA CASILLA: "Permitir importación de DLL"**. Sin esto, el robot no podrá conectarse a internet.
5. Luego ve a la pestaña de **Parámetros de entrada**, e introduce tu IP, tu Nombre de Sistema, tus límites y el multiplicador de riesgo (ej. `1.5` equivale al 150% del MaxDD).
6. Pulsa **Aceptar**.

### ¡La Comprobación! ✅
Si todo está correcto, en la pestaña "Expertos" (abajo en la terminal de MT5) verás un mensaje que dice `IronRisk Spy Inicializado via WinInet...` y a los **pocos segundos debería llegarte el primer mensaje con foto a tu Telegram** diciendo "Inicio de monitorización IronRisk Shield".
