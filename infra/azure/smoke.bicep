targetScope = 'resourceGroup'

@description('SHA-256 digest of the tested public image, without the sha256 prefix.')
@minLength(64)
@maxLength(64)
param digest string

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
  name: 'medintel-smoke'
  location: resourceGroup().location
  tags: tags
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: 180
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
          image: 'ghcr.io/acmedev0/medintel@sha256:${digest}'
          command: [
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
