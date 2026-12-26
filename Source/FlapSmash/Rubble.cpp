#include "Rubble.h"

#include "Art.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	constexpr float Lies = 5.f; // Seconds before the pieces shrink away, so a long level never fills up.
	constexpr float Shrinks = 0.7f;
	constexpr float PieceMass = 3.f;
}

ARubble::ARubble()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ARubble::Break(const USprite& Whole, const FVector& Speed)
{
	UArt& Art = UArt::Get(this);
	const TArray<FVector2D>* Middles = Art.Pieces(Whole.Name());
	if (!Middles)
	{
		return;
	}
	const FTransform Frame = Whole.GetComponentTransform();
	UMaterialInstanceDynamic* Paint = UMaterialInstanceDynamic::Create(Art.SolidMaterial, this);
	Paint->CopyParameterOverrides(Cast<UMaterialInstance>(Whole.GetMaterial(0)));
	Paint->SetScalarParameterValue(TEXT("Crack"), 0.35f);
	Paint->SetScalarParameterValue(TEXT("Flash"), 0.f);
	for (int32 i = 0; i < Middles->Num(); ++i)
	{
		UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this);
		Piece->SetStaticMesh(Art.Solid(FString::Printf(TEXT("%s_%d"), *Whole.Name(), i)));
		Piece->SetMaterial(0, Paint);
		Piece->SetWorldTransform(FTransform(Frame.GetRotation(), Frame.TransformPosition(FVector((*Middles)[i], 0.f)), Frame.GetScale3D()));
		Piece->SetCollisionObjectType(ECC_Destructible);
		Piece->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Piece->SetCollisionResponseToAllChannels(ECR_Ignore);
		Piece->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Piece->SetCollisionResponseToChannel(ECC_Destructible, ECR_Block);
		Piece->SetSimulatePhysics(true);
		Piece->RegisterComponent();
		Piece->SetMassOverrideInKg(NAME_None, PieceMass);
		Piece->SetAngularDamping(0.6f);
		const FVector Out = (Piece->GetComponentLocation() - Frame.GetLocation()).GetSafeNormal();
		Piece->SetPhysicsLinearVelocity(Speed * FMath::FRandRange(0.35f, 0.8f) + Out * FMath::FRandRange(80.f, 300.f)
			+ FVector(FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(-210.f, 230.f), FMath::FRandRange(80.f, 330.f)));
		Piece->SetPhysicsAngularVelocityInDegrees(FMath::VRand() * FMath::FRandRange(120.f, 560.f));
		Pieces.Add(Piece);
		Sizes.Add(Frame.GetScale3D());
	}
}

void ARubble::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	if (Age < Lies)
	{
		return;
	}
	if (Age > Lies + Shrinks)
	{
		Destroy();
		return;
	}
	const float Left = FMath::Max(1.f - (Age - Lies) / Shrinks, 0.02f);
	for (int32 i = 0; i < Pieces.Num(); ++i)
	{
		Pieces[i]->SetSimulatePhysics(false);
		Pieces[i]->SetWorldScale3D(Sizes[i] * Left);
	}
}
