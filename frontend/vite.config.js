import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import frappeui from 'frappe-ui/vite'

const srcDir = fileURLToPath(new URL('./src', import.meta.url))
const frappeUIDir = fileURLToPath(
  new URL('./node_modules/frappe-ui', import.meta.url)
)

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    // The app keeps its own build config and Jinja template, so only the
    // dev-server proxy is wanted from the frappe-ui plugin.
    frappeui({ frappeProxy: true, jinjaBootData: false, buildConfig: false }),
    vue(),
  ],
  resolve: {
    alias: {
      '@': srcDir,
    },
  },
  optimizeDeps: {
    esbuildOptions: {
      plugins: [frappeUISubpathImports()],
    },
  },
  build: {
    outDir: `../${path.basename(path.resolve('..'))}/public/frontend`,
    emptyOutDir: true,
    target: 'es2020',
    rollupOptions: {
      output: {
        manualChunks: {
          'frappe-ui': ['frappe-ui'],
        },
      },
    },
  },
})

// frappe-ui's internal `#utils/*`-style imports list fallback targets
// (`./src/utils/*`, then `./src/utils/*.ts`, ...). Vite's resolver tries each
// one, but esbuild's dep pre-bundler only tries the first, so `yarn dev` fails
// on `frappe-ui/experimental`. Resolve them here the way Vite does.
function frappeUISubpathImports() {
  const imports = readPackageImports(frappeUIDir)
  return {
    name: 'frappe-ui-subpath-imports',
    setup(build) {
      build.onResolve({ filter: /^#/ }, (args) => {
        if (!args.importer.startsWith(frappeUIDir)) return
        const file = resolveSubpathImport(imports, frappeUIDir, args.path)
        return file ? { path: file } : undefined
      })
    },
  }
}

function resolveSubpathImport(imports, packageDir, specifier) {
  for (const [pattern, targets] of Object.entries(imports)) {
    const prefix = pattern.replace(/\*$/, '')
    if (!pattern.endsWith('*') || !specifier.startsWith(prefix)) continue

    const rest = specifier.slice(prefix.length)
    for (const target of [targets].flat()) {
      if (typeof target !== 'string') continue
      const file = path.join(packageDir, target.replace('*', rest))
      if (isFile(file)) return file
    }
  }
}

function readPackageImports(packageDir) {
  const pkg = JSON.parse(
    fs.readFileSync(path.join(packageDir, 'package.json'), 'utf8')
  )
  return pkg.imports || {}
}

function isFile(file) {
  return fs.statSync(file, { throwIfNoEntry: false })?.isFile() ?? false
}
