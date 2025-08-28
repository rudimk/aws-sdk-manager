import boto3



# This function is used to return a Boto3 session after hopping through Porter's assume-role chain.
def initialiseAWSSession(projectId, clusterId, clusterRegion, PORTER_DB, upgradeCheckRecordId):
    with tracer.start_as_current_span("tessier.porter.run/initialise-aws-session"):
    # Let's open a session into Porter's primary AWS account
        with tracer.start_as_current_span("tessier.porter.run/initialise-porter-bastion-session"):
            clusterRecord = PORTER_DB.table("clusters").where("id", "=", clusterId).select("cloud_account_id").get()
            cloudAccountManager = PORTER_DB.table("cloud_accounts").where("id", "=", str(clusterRecord[0]['cloud_account_id'])).get()
            cloudAccountExternalId = PORTER_DB.table("aws_assume_role_chains").where("target_arn", "=", cloudAccountManager[0]["cloud_provider_credential_identifier"]).select("external_id").get()
            userCredentials = {"arn": cloudAccountManager[0]["cloud_provider_credential_identifier"], "external_id": cloudAccountExternalId[0]["external_id"]}
            porterPrimaryAccountSession = boto3.Session(aws_access_key_id=os.getenv('AWS_PORTER_ACCESS_KEY_ID'), aws_secret_access_key=os.getenv('AWS_PORTER_SECRET_ACCESS_KEY'))
            porterPrimaryAccountSTS = porterPrimaryAccountSession.client('sts')
            porterBastionAccess = porterPrimaryAccountSTS.assume_role(RoleArn=os.getenv('AWS_PORTER_BASTION_ROLE'), ExternalId=os.getenv('AWS_PORTER_BASTION_EXTERNAL_ID'), RoleSessionName=f"porter-upgrader-{upgradeCheckRecordId}")
            porterBastionAccessSession = boto3.Session(aws_access_key_id=porterBastionAccess['Credentials']['AccessKeyId'], aws_secret_access_key=porterBastionAccess['Credentials']['SecretAccessKey'], aws_session_token=porterBastionAccess['Credentials']['SessionToken'])
            with tracer.start_as_current_span("tessier.porter.run/initialise-capi-management-session"):
                porterBastionSts = porterBastionAccessSession.client('sts')
                capiManagementAccess = porterBastionSts.assume_role(RoleArn=os.getenv('AWS_PORTER_CAPI_ROLE'), RoleSessionName=f"porter-eks-cluster-manager")
                capiManagementSession = boto3.Session(aws_access_key_id=capiManagementAccess['Credentials']['AccessKeyId'], aws_secret_access_key=capiManagementAccess['Credentials']['SecretAccessKey'], aws_session_token=capiManagementAccess['Credentials']['SessionToken'])
                with tracer.start_as_current_span("tessier.porter.run/initialise-customer-session"):
                    capiManagementSts = capiManagementSession.client('sts')
                    customerSession = capiManagementSts.assume_role(RoleArn=userCredentials["arn"], ExternalId=userCredentials["external_id"], RoleSessionName=f"porter-upgrader-{upgradeCheckRecordId}")
                    customerAccount = boto3.Session(aws_access_key_id=customerSession['Credentials']['AccessKeyId'], aws_secret_access_key=customerSession['Credentials']['SecretAccessKey'], aws_session_token=customerSession['Credentials']['SessionToken'])
                    awsAccessKey = customerSession['Credentials']['AccessKeyId']
                    awsSecretAccessKey = customerSession['Credentials']['SecretAccessKey']
                    awsSessionToken = customerSession['Credentials']['SessionToken']
                    customerSession = boto3.Session(aws_access_key_id=awsAccessKey, aws_secret_access_key=awsSecretAccessKey, aws_session_token=awsSessionToken, region_name=clusterRegion)
                    return customerSession.client('eks'), customerSession.client('ec2') 