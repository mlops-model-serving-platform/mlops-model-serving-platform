pipeline {
  agent any
  environment {
    REGISTRY = 'docker.io/hadjersilmi0000'
    IMAGE    = 'mlops-ci-sandbox'
    TAG      = "${env.GIT_COMMIT.take(7)}"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }

    stage('Build') {
      steps {
        sh 'python3 -m venv .venv'
        sh '. .venv/bin/activate && pip install --upgrade pip pytest'
      }
    }

    stage('Test') {
      steps { sh '. .venv/bin/activate && cd ci-sandbox && pytest' }
    }

    stage('Build Docker Images') {
      steps { sh 'docker build -t $IMAGE ./ci-sandbox' }
    }

    stage('Tag Images') {
      steps { sh 'docker tag $IMAGE $REGISTRY/$IMAGE:$TAG' }
    }

    stage('Push Images') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub',
                         usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
          sh 'echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin'
          sh 'docker push $REGISTRY/$IMAGE:$TAG'
        }
      }
    }
  }
  post {
    failure { echo "Pipeline FAILED at commit ${env.GIT_COMMIT.take(7)}. Nothing was deployed." }
    success { echo "Pipeline OK. Image: ${REGISTRY}/${IMAGE}:${TAG}" }
  }
}
