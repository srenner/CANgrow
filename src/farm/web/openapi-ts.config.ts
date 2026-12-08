import { defineConfig } from '@hey-api/openapi-ts';

export default defineConfig({
  input: 'http://localhost:8000/openapi.json',
  output: 'src/api',
  plugins: [
      '@hey-api/typescript',
      {
        name: '@hey-api/client-axios',
        baseUrl: 'http://localhost:8000',
      },
      {
        name: '@hey-api/sdk',
        asClass: true,
      }
    ],
});