targetScope = 'resourceGroup'

var sourceImage = 'docker.io/library/python@sha256:518f3ae28bcdfb56cdc13b4e00b3a39e4d3e89cfbeed2c3dc445705cf3a21672'
var sourceScript = '''
set -eu
mkdir /tmp/medintel
cd /tmp/medintel
curl -fsSL --retry 2 --max-time 45 https://codeload.github.com/AcmeDev0/medintel/tar.gz/52308f47a77db296071c921633741d3e0e91cf33 -o src.tar.gz
echo '54c72dc251cd206c317b1ff74c379dc5ae8b275d18dbdcfe334c515efa0bfcf3  src.tar.gz' | sha256sum -c -
tar xzf src.tar.gz --strip-components=1
python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -q -r requirements.txt
python -m scripts.staging_smoke
mkdir /tmp/result
echo 'MedIntel startup checks passed for 52308f4' > /tmp/result/index.html
exec python -m http.server 8000 --directory /tmp/result
'''

var tags = {
  project: 'medintel'
  environment: 'staging'
}

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'medintel-smoke-env'
  location: 'spaincentral'
  tags: tags
  properties: {
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
}

// Express supports HTTP apps. Keep the API loopback-only and expose only test success internally.
resource smoke 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'medintel-source-smoke'
  location: 'spaincentral'
  tags: tags
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: false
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
          name: 'api-check'
          image: sourceImage
          command: [
            '/bin/sh'
            '-c'
            sourceScript
          ]
          probes: [
            {
              type: 'Startup'
              httpGet: {
                path: '/'
                port: 8000
              }
              periodSeconds: 5
              failureThreshold: 60
            }
          ]
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
        }
      ]
    }
  }
}
