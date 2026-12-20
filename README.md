# Teatros de Valencia

Página personal con la programación de teatros de Valencia, con filtro por día, sala y búsqueda. Se actualiza sola cada noche con GitHub Actions y se publica con GitHub Pages.

## Salas conectadas (primera fase)
Teatre Talia, Teatro Olympia, Teatro Rialto y Teatro Principal (este último, ahora en el Teatre Martín i Soler). El resto de salas aparecen en la página como "todavía sin conectar" y se irán añadiendo.

## Puesta en marcha
1. En GitHub, crea un repositorio **público** nuevo llamado `Teatros`.
2. Con GitHub Desktop: **File > Clone repository**, elige `Teatros`, y copia dentro **el contenido** de esta carpeta (incluida la carpeta oculta `.github`). Pulsa **Commit to main** y **Push origin**.
3. En GitHub, **Settings > Actions > General > Workflow permissions**: elige **Read and write permissions** y guarda.
4. **Settings > Pages**: Source **Deploy from a branch**, rama `main`, carpeta `/ (root)`, y guarda.
5. Pestaña **Actions > Actualizar teatros > Run workflow**. No subas nada mientras corre.
6. Abre `https://TU_USUARIO.github.io/Teatros/`.

Si el paso 5 no te deja lanzarlo, comprueba que existe `.github/workflows/update.yml` en el repositorio. Si falta, créalo desde la web con **Add file > Create new file**.

## Si algo falla
Abre la ejecución en **Actions** y mira el paso **Recoger programación**: dice cuántos espectáculos encuentra en cada sala. Si una sala sale con 0, copia el registro y pásaselo a Claude para ajustar el lector.

## Aviso
Los datos se leen de las webs oficiales de cada sala. Pueden cambiar su diseño o limitar el acceso automático en cualquier momento. El script espera 1,5 segundos entre peticiones. Úsalo solo para uso personal.
