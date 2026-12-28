targetScope = 'resourceGroup'

resource env 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: 'medintel-smoke-env'
}

// Fetch only four public, hash-pinned files. No credentials, model downloads or npm installs.
var bootstrap = '''
const fs=require('node:fs'), crypto=require('node:crypto');
const hashes={
  'beta/api.mjs':
    '915fec3419ef06aa77bfe764abfab3a3da4983ed14261a4516d41b75bd7c0db4',
  'beta/terms.json':'865704f18f19bad44f019f4582bed4768de18784debdcc118918b22c06a3c40e',
  'corpus/phase8.jsonl':'8510a1210422f38c585d179ff68838b67908722ec81f642303b060488c746576',
  'corpus/phase9.jsonl':'985f4aaaa3611836f194359a8d173c431fc6be83dbffcbc741994e676e5a48ae'
};
process.chdir(fs.mkdtempSync('/tmp/catalogue-'));
fs.mkdirSync('beta');
fs.mkdirSync('corpus');
Promise.all(Object.entries(hashes).map(async ([file,hash])=>{
  const r=await fetch('https://raw.githubusercontent.com/AcmeDev0/medintel/f92e0efe9e0fea553f99e23641b13458cd6e0eab/'+file,{signal:AbortSignal.timeout(30000)});
  const bytes=Buffer.from(await r.arrayBuffer());
  if(!r.ok || crypto.createHash('sha256').update(bytes).digest('hex')!==hash) throw Error(file);
  fs.writeFileSync(file,bytes);
})).then(()=>import('file://'+process.cwd()+'/beta/api.mjs'));
'''

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'medintel-beta-api'
  location: 'spaincentral'
  tags: {
    project: 'medintel'
    environment: 'beta'
  }
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8000
        allowInsecure: false
      }
    }
    template: {
      scale: {
        minReplicas: 0
        maxReplicas: 1
      }
      containers: [
        {
          name: 'catalogue'
          image: 'docker.io/library/node@sha256:1e2a191da7ef812346099744c3eabe9206ad21fdde53e9c2f5d2eaa76aeb60e0'
          command: [
            'node'
            '-e'
            bootstrap
          ]
          env: [
            {
              name: 'HOST'
              value: '0.0.0.0'
            }
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
        }
      ]
    }
  }
}
output origin string = 'https://${api.properties.configuration.ingress.fqdn}'
