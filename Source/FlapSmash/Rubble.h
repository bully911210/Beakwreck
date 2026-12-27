#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Rubble.generated.h"

class UStaticMeshComponent;
class USprite;

/** The real pieces of one broken block. They fall, tumble and pile up, but never touch the blocks or the bird, so they cannot change a shot. */
UCLASS()
class ARubble : public AActor
{
	GENERATED_BODY()
public:
	ARubble();
	virtual void Tick(float DeltaSeconds) override;
	void Break(const USprite& Whole, const FVector& Speed);

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Pieces;
	TArray<FVector> Sizes;
	float Age = 0.f;
};
