package com.goldenminecart.client;

import com.goldenminecart.GoldenMinecart;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import java.util.Objects;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.client.model.object.cart.MinecartModel;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.block.BlockModelRenderState;
import net.minecraft.client.renderer.block.BlockModelResolver;
import net.minecraft.client.renderer.block.model.BlockDisplayContext;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.state.MinecartRenderState;
import net.minecraft.client.renderer.state.level.CameraRenderState;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.vehicle.minecart.MinecartBehavior;
import net.minecraft.world.entity.vehicle.minecart.NewMinecartBehavior;
import net.minecraft.world.entity.vehicle.minecart.OldMinecartBehavior;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Quaternionfc;

/**
 * Renders the Golden Minecart. This is a port of vanilla's
 * {@code AbstractMinecartRenderer} (the vanilla one hardcodes the vanilla
 * minecart texture), modified only to use the golden texture and to be a
 * concrete renderer for {@link GoldenMinecart}.
 */
public class GoldenMinecartRenderer extends EntityRenderer<GoldenMinecart, MinecartRenderState> {
	private static final Identifier MINECART_LOCATION = Identifier.fromNamespaceAndPath(
			"goldenminecart", "textures/entity/minecart/golden_minecart.png");
	private static final float DISPLAY_BLOCK_SCALE = 0.75f;
	public static final BlockDisplayContext BLOCK_DISPLAY_CONTEXT = BlockDisplayContext.create();

	protected final MinecartModel model;
	private final BlockModelResolver blockModelResolver;

	public GoldenMinecartRenderer(EntityRendererProvider.Context context) {
		super(context);
		this.shadowRadius = 0.7f;
		this.model = new MinecartModel(context.bakeLayer(ModelLayers.MINECART));
		this.blockModelResolver = context.getBlockModelResolver();
	}

	@Override
	public MinecartRenderState createRenderState() {
		return new MinecartRenderState();
	}

	@Override
	public void submit(MinecartRenderState state, PoseStack poseStack, SubmitNodeCollector submitNodeCollector, CameraRenderState camera) {
		super.submit(state, poseStack, submitNodeCollector, camera);
		poseStack.pushPose();
		long seed = state.offsetSeed;
		float offsetX = (((float) (seed >> 16 & 7L) + 0.5f) / 8.0f - 0.5f) * 0.004f;
		float offsetY = (((float) (seed >> 20 & 7L) + 0.5f) / 8.0f - 0.5f) * 0.004f;
		float offsetZ = (((float) (seed >> 24 & 7L) + 0.5f) / 8.0f - 0.5f) * 0.004f;
		poseStack.translate(offsetX, offsetY, offsetZ);
		if (state.isNewRender) {
			newRender(state, poseStack);
		} else {
			oldRender(state, poseStack);
		}
		float hurt = state.hurtTime;
		if (hurt > 0.0f) {
			poseStack.mulPose(Axis.XP.rotationDegrees(Mth.sin(hurt) * hurt * state.damageTime / 10.0f * state.hurtDir));
		}
		if (!state.displayBlockModel.isEmpty()) {
			poseStack.pushPose();
			poseStack.scale(DISPLAY_BLOCK_SCALE, DISPLAY_BLOCK_SCALE, DISPLAY_BLOCK_SCALE);
			poseStack.translate(-0.5f, (float) (state.displayOffset - 8) / 16.0f, 0.5f);
			poseStack.mulPose(Axis.YP.rotationDegrees(90.0f));
			this.submitMinecartContents(state, state.displayBlockModel, poseStack, submitNodeCollector, state.lightCoords);
			poseStack.popPose();
		}
		poseStack.scale(-1.0f, -1.0f, 1.0f);
		submitNodeCollector.submitModel(this.model, state, poseStack, MINECART_LOCATION, state.lightCoords, OverlayTexture.NO_OVERLAY, state.outlineColor, null);
		poseStack.popPose();
	}

	private static void newRender(MinecartRenderState state, PoseStack poseStack) {
		poseStack.mulPose(Axis.YP.rotationDegrees(state.yRot));
		poseStack.mulPose(Axis.ZP.rotationDegrees(-state.xRot));
		poseStack.translate(0.0f, 0.375f, 0.0f);
	}

	private static void oldRender(MinecartRenderState state, PoseStack poseStack) {
		double entityX = state.x;
		double entityY = state.y;
		double entityZ = state.z;
		float xRot = state.xRot;
		float rotation = state.yRot;
		if (state.posOnRail != null && state.frontPos != null && state.backPos != null) {
			Vec3 frontPos = state.frontPos;
			Vec3 backPos = state.backPos;
			poseStack.translate(state.posOnRail.x - entityX, (frontPos.y + backPos.y) / 2.0 - entityY, state.posOnRail.z - entityZ);
			Vec3 direction = backPos.add(-frontPos.x, -frontPos.y, -frontPos.z);
			if (direction.length() != 0.0) {
				direction = direction.normalize();
				rotation = (float) (Math.atan2(direction.z, direction.x) * 180.0 / Math.PI);
				xRot = (float) (Math.atan(direction.y) * 73.0);
			}
		}
		poseStack.translate(0.0f, 0.375f, 0.0f);
		poseStack.mulPose(Axis.YP.rotationDegrees(180.0f - rotation));
		poseStack.mulPose(Axis.ZP.rotationDegrees(-xRot));
	}

	@Override
	public void extractRenderState(GoldenMinecart entity, MinecartRenderState state, float partialTicks) {
		super.extractRenderState(entity, state, partialTicks);
		MinecartBehavior minecartBehavior = entity.getBehavior();
		if (minecartBehavior instanceof NewMinecartBehavior behavior) {
			newExtractState(entity, behavior, state, partialTicks);
			state.isNewRender = true;
		} else if (minecartBehavior instanceof OldMinecartBehavior behavior) {
			oldExtractState(entity, behavior, state, partialTicks);
			state.isNewRender = false;
		}
		long seed = (long) entity.getId() * 493286711L;
		state.offsetSeed = seed * seed * 4392167121L + seed * 98761L;
		state.hurtTime = entity.getHurtTime() - partialTicks;
		state.hurtDir = entity.getHurtDir();
		state.damageTime = Math.max(entity.getDamage() - partialTicks, 0.0f);
		state.displayOffset = entity.getDisplayOffset();
		this.blockModelResolver.update(state.displayBlockModel, entity.getDisplayBlockState(), BLOCK_DISPLAY_CONTEXT);
	}

	private static void newExtractState(GoldenMinecart entity, NewMinecartBehavior behavior, MinecartRenderState state, float partialTicks) {
		if (behavior.cartHasPosRotLerp()) {
			state.renderPos = behavior.getCartLerpPosition(partialTicks);
			state.xRot = behavior.getCartLerpXRot(partialTicks);
			state.yRot = behavior.getCartLerpYRot(partialTicks);
		} else {
			state.renderPos = null;
			state.xRot = entity.getXRot();
			state.yRot = entity.getYRot();
		}
	}

	private static void oldExtractState(GoldenMinecart entity, OldMinecartBehavior behavior, MinecartRenderState state, float partialTicks) {
		float HALF_LENGTH = 0.3f;
		state.xRot = entity.getXRot(partialTicks);
		state.yRot = entity.getYRot(partialTicks);
		double entityX = state.x;
		double entityY = state.y;
		double entityZ = state.z;
		Vec3 pos = behavior.getPos(entityX, entityY, entityZ);
		if (pos != null) {
			state.posOnRail = pos;
			Vec3 p0 = behavior.getPosOffs(entityX, entityY, entityZ, HALF_LENGTH);
			Vec3 p1 = behavior.getPosOffs(entityX, entityY, entityZ, -HALF_LENGTH);
			state.frontPos = Objects.requireNonNullElse(p0, pos);
			state.backPos = Objects.requireNonNullElse(p1, pos);
		} else {
			state.posOnRail = null;
			state.frontPos = null;
			state.backPos = null;
		}
	}

	protected void submitMinecartContents(MinecartRenderState state, BlockModelRenderState blockModel, PoseStack poseStack, SubmitNodeCollector submitNodeCollector, int lightCoords) {
		blockModel.submit(poseStack, submitNodeCollector, lightCoords, OverlayTexture.NO_OVERLAY, state.outlineColor);
	}

	@Override
	protected AABB getBoundingBoxForCulling(GoldenMinecart entity) {
		AABB aabb = super.getBoundingBoxForCulling(entity);
		if (!entity.getDisplayBlockState().isAir()) {
			return aabb.expandTowards(0.0, (double) (entity.getDisplayOffset() * DISPLAY_BLOCK_SCALE / 16.0f), 0.0);
		}
		return aabb;
	}

	@Override
	public Vec3 getRenderOffset(MinecartRenderState state) {
		Vec3 offset = super.getRenderOffset(state);
		if (state.isNewRender && state.renderPos != null) {
			return offset.add(state.renderPos.x - state.x, state.renderPos.y - state.y, state.renderPos.z - state.z);
		}
		return offset;
	}
}
