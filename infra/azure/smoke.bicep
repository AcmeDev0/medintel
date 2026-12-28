targetScope = 'resourceGroup'

@description('MedIntel SHA-256 image digest without prefix. Omit for the pinned source test.')
@maxLength(64)
param digest string = ''

var sourceTest = empty(digest)
var sourceImage = 'docker.io/library/python@sha256:518f3ae28bcdfb56cdc13b4e00b3a39e4d3e89cfbeed2c3dc445705cf3a21672'
var sourceScript = '''
set -eu
mkdir /tmp/medintel
cd /tmp/medintel
curl -fsSL --retry 2 --max-time 45 https://codeload.github.com/AcmeDev0/medintel/tar.gz/52308f47a77db296071c921633741d3e0e91cf33 -o src.tar.gz
echo '54c72dc251cd206c317b1ff74c379dc5ae8b275d18dbdcfe334c515efa0bfcf3  src.tar.gz' | sha256sum -c -
tar xzf src.tar.gz --strip-components=1
python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -q -r requirements.txt
exec python -m scripts.staging_smoke
'''

var tags = {
  project: 'medintel'
  environment: 'staging'
}

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'medintel-smoke-env'
  location: resourceGroup().location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'none'
    }
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
}

resource job 'Microsoft.App/jobs@2024-03-01' = {
  name: sourceTest ? 'medintel-source-smoke' : 'medintel-smoke'
  location: resourceGroup().location
  tags: tags
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: sourceTest ? 420 : 180
      replicaRetryLimit: 0
      manualTriggerConfig: {
        parallelism: 1
        replicaCompletionCount: 1
      }
    }
    template: {
      containers: [
        {
          name: 'api-check'
          image: sourceTest ? sourceImage : 'ghcr.io/acmedev0/medintel@sha256:${digest}'
          command: sourceTest ? [
            '/bin/sh'
            '-c'
            sourceScript
          ] : [
            'python'
            '-m'
            'scripts.staging_smoke'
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
