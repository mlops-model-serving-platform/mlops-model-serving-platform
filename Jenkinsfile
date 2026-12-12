pipeline {
  agent any
  environment {
    REGISTRY = 'docker.io/hadjersilmi0000'
    TAG      = "${env.GIT_COMMIT.take(7)}"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }

    stage('Build') {
      steps {
        sh 'python3 -m venv .venv'
        sh '. .venv/bin/activate && pip install --retries 10 --timeout 60 pytest'
        sh '. .venv/bin/activate && pip install --retries 10 --timeout 60 -r api/requirements.txt -r inference/requirements.txt'
      }
    }

    stage('Test') {
      steps { sh '. .venv/bin/activate && bash run_tests.sh' }
    }

    stage('Build Docker Images') {
      steps {
        sh 'docker build -t mlops-api ./api'
        sh 'docker build -t mlops-inference ./inference'
      }
    }

    stage('Tag Images') {
      steps {
        sh 'docker tag mlops-api $REGISTRY/mlops-api:$TAG'
        sh 'docker tag mlops-inference $REGISTRY/mlops-inference:$TAG'
      }
    }

    stage('Push Images') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub',
                         usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
          sh 'echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin'
          sh 'docker push $REGISTRY/mlops-api:$TAG'
          sh 'docker push $REGISTRY/mlops-inference:$TAG'
        }
      }
    }

    stage('Deploy') {
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'kubectl set image deployment/api api=$REGISTRY/mlops-api:$TAG'
          sh 'kubectl set image deployment/inference inference=$REGISTRY/mlops-inference:$TAG'
          sh 'kubectl rollout status deployment/api --timeout=300s'
          sh 'kubectl rollout status deployment/inference --timeout=300s'
        }
      }
    }
  }
  post {
    failure { echo "Pipeline FAILED at commit ${env.GIT_COMMIT.take(7)}. Nothing was deployed." }
    success { echo "Pipeline OK. Images: ${REGISTRY}/mlops-api:${TAG} and ${REGISTRY}/mlops-inference:${TAG}" }
  }
}
