// Runs Trivy on the checked-out code, which it sees as /src (read-only).
// Version 0.77.0, pinned by digest because attackers replaced some Trivy releases in 2026.
def trivy(args) {
  sh """
    docker run --rm -v "\$WORKSPACE:/src:ro" -v trivy-cache:/root/.cache/trivy \
      ghcr.io/aquasecurity/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36 \
      ${args}
  """
}

pipeline {
  agent any

  // Ask GitHub for new commits about every 2 minutes.
  triggers { pollSCM('H/2 * * * *') }

  options {
    disableConcurrentBuilds()
    timeout(time: 20, unit: 'MINUTES')
  }

  stages {
    // A failure in any stage from here to Migration check stops the pipeline there,
    // so the old version keeps running.

    // Looks for passwords, tokens and API keys in the code.
    stage('Secret scan') {
      steps {
        trivy('fs --quiet --scanners secret --exit-code 1 /src')
      }
    }

    // The checks run inside the test image, so the server needs no Python.
    stage('Build images') {
      steps {
        // Retried because downloads from Docker Hub sometimes time out.
        retry(3) {
          sh 'docker build --pull --target test -t grocery-backend-test .'
          sh 'docker build --pull -t grocery-backend:$BUILD_NUMBER .'
        }
      }
    }

    stage('Lint') {
      steps {
        sh 'docker run --rm grocery-backend-test ruff check .'
        sh 'docker run --rm grocery-backend-test ruff format --check .'
      }
    }

    stage('Unit tests') {
      steps {
        sh 'docker run --rm grocery-backend-test pytest'
      }
    }

    // Creates an empty database and fails if a model change has no migration.
    stage('Migration check') {
      steps {
        sh 'docker run --rm grocery-backend-test sh -c "alembic upgrade head && alembic check"'
      }
    }

    // Marks the build yellow but still deploys: a new advisory can appear any day, even
    // when the code has not changed. For the image, only problems with a fix are reported.
    stage('Vulnerability scan') {
      steps {
        catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
          sh 'docker run --rm grocery-backend-test pip-audit -r requirements.txt'
        }
        catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
          trivy('fs --quiet --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1 /src')
        }
        catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
          sh 'docker save -o image.tar grocery-backend:$BUILD_NUMBER'
          trivy('image --quiet --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --input /src/image.tar')
        }
      }
      post { always { sh 'rm -f image.tar' } }
    }

    // The grocery-data volume holds the database, so it survives every deploy.
    stage('Deploy') {
      steps {
        sh 'docker network inspect appnet >/dev/null 2>&1 || docker network create appnet'
        sh 'docker rm -f grocery-backend || true'
        sh '''
          docker run -d --name grocery-backend --network appnet \
            --restart unless-stopped \
            -v grocery-data:/data \
            grocery-backend:$BUILD_NUMBER
        '''
      }
    }

    stage('Health check') {
      steps {
        retry(10) {
          sleep 3
          sh '''docker exec grocery-backend python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:8000/api/health').read())"'''
        }
      }
    }
  }

  post {
    failure { sh 'docker logs --tail 50 grocery-backend || true' }
  }
}
